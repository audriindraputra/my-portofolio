"""Score the model on the hand-written test set and export the portfolio demo's data.

    python -m coffee_chat.evaluate            # writes results/ and the site's data module

The site is static, so it cannot run the model. Instead this script runs the model on
every held-out test message and stores its real output; the demo replays those outputs.
"""

import argparse
import json
from pathlib import Path

from .labels import ENTITIES, INTENTS, read_examples, spans_from_tags, word_tags
from .model import load, predict

ROOT = Path(__file__).resolve().parents[1]
SITE_DATA = ROOT.parents[1] / "app" / "static" / "js" / "explainers" / "coffee-chat-data.js"

# Below this confidence, an app should not act alone: the message goes to a person.
REVIEW_THRESHOLD = 0.8

# The conversation the demo replays, in order. Every line is from data/test.txt.
CHAT_SCRIPT = [
    "halo kak, selamat pagi",
    "bolehkah saya memesan?",
    "mau 2 gelas kopi aren less sugar ya, diambil jam 3",
    "kalau ukuran besar nambah berapa",
    "kak tolong cold brew 1 sama pisang goreng 2 porsi",
    "affogato harganya berapa kak?",
    "kok es kopi susunya kemanisan banget",
    "makasih banyak kak 🙏",
]


def f1(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0}


def review_reasons(intent: str, confidence: float, entities: list[dict]) -> list[str]:
    """Why a message needs a person: the intent or any entity is below the threshold."""
    reasons = []
    if confidence < REVIEW_THRESHOLD:
        reasons.append(f"intent ({intent}) only {confidence:.0%} sure")
    for ent in entities:
        if ent["score"] < REVIEW_THRESHOLD:
            reasons.append(
                f"“{ent['text']}” as {ent['label'].lower()} only {ent['score']:.0%} sure"
            )
    return reasons


def entity_set(text, spans) -> set:
    # Gold spans are snapped to whole words the same way the model's are.
    return {(s.start, s.end, s.label) for s in spans_from_tags(text, word_tags(text, spans))}


def to_record(entities: list[dict], intent: str) -> dict:
    """Turn entities into the structured record an app would store.

    An order becomes line items: a product collects the quantity just before it and the
    quantity and variants after it. Other intents keep the entities they mention.
    """
    if intent != "order":
        mentions = {}
        for ent in entities:
            mentions.setdefault(ent["label"].lower(), []).append(ent["text"])
        return {"intent": intent, **mentions}
    items, pending = [], {"qty": None, "variants": []}
    record = {"intent": "order", "items": items}
    for ent in entities:
        label, text = ent["label"], ent["text"]
        current = items[-1] if items else None
        if label == "PRODUCT":
            items.append({"product": text, "qty": pending["qty"], "variants": pending["variants"]})
            pending = {"qty": None, "variants": []}
        elif label == "TIME":
            record["pickup"] = text
        elif label == "QTY":
            if current and current["qty"] is None and not pending["variants"]:
                current["qty"] = text
            else:
                pending["qty"] = text
        elif current and pending["qty"] is None:
            current["variants"].append(text)
        else:
            pending["variants"].append(text)
    for line in items:
        if not line["variants"]:
            del line["variants"]
        if line["qty"] is None:
            line["qty"] = "1 (default)"
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", type=Path, default=ROOT / "artifacts" / "model")
    parser.add_argument("--test", type=Path, default=ROOT / "data" / "test.txt")
    parser.add_argument("--train", type=Path, default=ROOT / "artifacts" / "train.tsv")
    parser.add_argument("--site-data", type=Path, default=SITE_DATA)
    args = parser.parse_args()

    model, tokenizer = load(args.model)
    meta = json.loads((args.model / "meta.json").read_text(encoding="utf-8"))
    test = read_examples(args.test)
    train = read_examples(args.train)
    known_products = {s.text(ex.text).lower() for ex in train for s in ex.spans}

    preds = []
    for start in range(0, len(test), 32):
        preds += predict(model, tokenizer, [ex.text for ex in test[start : start + 32]])

    # ---- intent ----
    correct = sum(p["intent"] == ex.intent for p, ex in zip(preds, test, strict=True))
    per_intent = {}
    for name in INTENTS:
        tp = sum(p["intent"] == name == ex.intent for p, ex in zip(preds, test, strict=True))
        fp = sum(p["intent"] == name != ex.intent for p, ex in zip(preds, test, strict=True))
        fn = sum(ex.intent == name != p["intent"] for p, ex in zip(preds, test, strict=True))
        per_intent[name] = {**f1(tp, fp, fn), "support": sum(ex.intent == name for ex in test)}

    # ---- entities: a span counts only if its words and label both match exactly ----
    counts = {label: [0, 0, 0] for label in ENTITIES}
    unseen = [0, 0]  # unseen-product spans found, total
    records = []
    for p, ex in zip(preds, test, strict=True):
        gold = entity_set(ex.text, ex.spans)
        guess = {(e["start"], e["end"], e["label"]) for e in p["entities"]}
        for label in ENTITIES:
            counts[label][0] += len({g for g in gold & guess if g[2] == label})
            counts[label][1] += len({g for g in guess - gold if g[2] == label})
            counts[label][2] += len({g for g in gold - guess if g[2] == label})
        # A product is new when its labelled text never appears in training. Check the label
        # as written ("es kopi susu"), not the whole-word span ("es kopi susunya").
        unknown = [
            s
            for s in ex.spans
            if s.label == "PRODUCT" and s.text(ex.text).lower() not in known_products
        ]
        new_items = []
        for s, e, label in sorted(gold):
            if label == "PRODUCT" and any(u.start < e and s < u.end for u in unknown):
                new_items.append({"start": s, "end": e, "text": ex.text[s:e]})
                unseen[1] += 1
                unseen[0] += (s, e, label) in guess
        records.append(
            {
                "text": ex.text,
                "gold": {
                    "intent": ex.intent,
                    "entities": [
                        {"start": s, "end": e, "label": lab} for s, e, lab in sorted(gold)
                    ],
                },
                "intent": p["intent"],
                "confidence": round(p["intent_probs"][p["intent"]], 3),
                "probs": {k: round(v, 3) for k, v in p["intent_probs"].items()},
                "entities": [{**e, "score": round(e["score"], 3)} for e in p["entities"]],
                "record": to_record(p["entities"], p["intent"]),
                "newItems": new_items,
                "intentCorrect": p["intent"] == ex.intent,
                "entitiesCorrect": guess == gold,
                "review": review_reasons(
                    p["intent"], p["intent_probs"][p["intent"]], p["entities"]
                ),
            }
        )
    totals = [sum(c[i] for c in counts.values()) for i in range(3)]

    metrics = {
        "model": meta,
        "test_messages": len(test),
        "intent_accuracy": correct / len(test),
        "intent_macro_f1": sum(v["f1"] for v in per_intent.values()) / len(INTENTS),
        "per_intent": per_intent,
        "entity_micro": f1(*totals),
        "per_entity": {k: {**f1(*v), "support": v[0] + v[2]} for k, v in counts.items()},
        "unseen_product_recall": unseen[0] / unseen[1] if unseen[1] else None,
        "unseen_product_spans": unseen[1],
        "fully_correct": sum(r["intentCorrect"] and r["entitiesCorrect"] for r in records),
        # confusion[expected][predicted] = number of messages
        "intent_confusion": {
            g: {
                q: sum(r["gold"]["intent"] == g and r["intent"] == q for r in records)
                for q in INTENTS
            }
            for g in INTENTS
        },
        "review": review_summary(records),
    }
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    (results / "test_predictions.json").write_text(
        json.dumps(records, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    by_text = {r["text"]: r for r in records}
    missing = [t for t in CHAT_SCRIPT if t not in by_text]
    if missing:
        raise SystemExit(f"chat script lines not in the test set: {missing}")
    write_site_data(args.site_data, metrics, [by_text[t] for t in CHAT_SCRIPT], records)

    print(json.dumps({k: v for k, v in metrics.items() if not isinstance(v, dict)}, indent=2))
    print("entity micro F1:", round(metrics["entity_micro"]["f1"], 3))
    for r in records:
        if not (r["intentCorrect"] and r["entitiesCorrect"]):
            print("  miss:", r["text"], "->", r["intent"], [e["text"] for e in r["entities"]])


def review_summary(records: list[dict]) -> dict:
    """How well "send low-confidence messages to a person" catches the mistakes."""
    wrong = [r for r in records if not (r["intentCorrect"] and r["entitiesCorrect"])]
    flagged = [r for r in records if r["review"]]
    return {
        "threshold": REVIEW_THRESHOLD,
        "flagged": len(flagged),
        "wrong": len(wrong),
        "wrong_flagged": sum(bool(r["review"]) for r in wrong),
        "right_flagged": sum(r["intentCorrect"] and r["entitiesCorrect"] for r in flagged),
        "auto_messages": len(records) - len(flagged),
        "auto_correct": sum(
            r["intentCorrect"] and r["entitiesCorrect"] for r in records if not r["review"]
        ),
    }


def write_site_data(path: Path, metrics: dict, chat: list, test: list) -> None:
    def js(value) -> str:
        return json.dumps(value, ensure_ascii=False, indent=1)

    summary = {
        "baseModel": metrics["model"]["base_model"],
        "trainMessages": metrics["model"]["train_messages"],
        "testMessages": metrics["test_messages"],
        "intentAccuracy": round(metrics["intent_accuracy"], 4),
        "intentMacroF1": round(metrics["intent_macro_f1"], 4),
        "entityF1": round(metrics["entity_micro"]["f1"], 4),
        "unseenProductRecall": round(metrics["unseen_product_recall"], 4),
        "unseenProductSpans": metrics["unseen_product_spans"],
        "fullyCorrect": metrics["fully_correct"],
        "perIntent": {k: round(v["f1"], 4) for k, v in metrics["per_intent"].items()},
        "perEntity": {k: round(v["f1"], 4) for k, v in metrics["per_entity"].items()},
        "trainMinutes": metrics["model"]["train_minutes"],
        "confusion": metrics["intent_confusion"],
        "review": {
            "threshold": metrics["review"]["threshold"],
            "flagged": metrics["review"]["flagged"],
            "wrong": metrics["review"]["wrong"],
            "wrongFlagged": metrics["review"]["wrong_flagged"],
            "rightFlagged": metrics["review"]["right_flagged"],
            "autoMessages": metrics["review"]["auto_messages"],
            "autoCorrect": metrics["review"]["auto_correct"],
        },
    }
    path.write_text(
        "// Generated by ml/coffee-chat (python -m coffee_chat.evaluate). Do not edit by hand.\n"
        "// Real outputs of the fine-tuned model on held-out, hand-written messages to a\n"
        "// fictional coffee shop. None of these messages were in the synthetic training data.\n\n"
        f"export const SUMMARY = {js(summary)};\n\n"
        f"export const CHAT = {js(chat)};\n\n"
        f"export const TEST = {js(test)};\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()

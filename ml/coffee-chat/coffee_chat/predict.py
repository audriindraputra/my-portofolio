"""Run the trained model on any message you type.

python -m coffee_chat.predict "kak mau 2 kopi aren less sugar, ambil jam 4"
python -m coffee_chat.predict            # interactive: one message per line
"""

import json
import sys

from .evaluate import ROOT, to_record
from .model import load, predict


def show(model, tokenizer, text: str) -> None:
    result = predict(model, tokenizer, [text])[0]
    print(json.dumps(to_record(result["entities"], result["intent"]), ensure_ascii=False))
    probs = sorted(result["intent_probs"].items(), key=lambda kv: -kv[1])
    print("  intent:", ", ".join(f"{k} {v:.0%}" for k, v in probs[:3]))
    for ent in result["entities"]:
        print(f"  {ent['label']:<8} {ent['text']!r} ({ent['score']:.0%})")


def main() -> None:
    model, tokenizer = load(ROOT / "artifacts" / "model")
    if len(sys.argv) > 1:
        show(model, tokenizer, " ".join(sys.argv[1:]))
        return
    for line in sys.stdin:
        if line.strip():
            show(model, tokenizer, line.strip())


if __name__ == "__main__":
    main()

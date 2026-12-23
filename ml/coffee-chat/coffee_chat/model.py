"""One IndoBERT encoder with two heads: intent (whole message) and BIO tags (each word).

Sharing the encoder means one forward pass answers both questions, and each task helps
the other: knowing a message names a product and a quantity makes "order" more likely.
"""

import json
from pathlib import Path

import torch
from safetensors.torch import load_file, save_file
from torch import nn
from transformers import AutoConfig, AutoModel, AutoTokenizer

from .labels import BIO_TAGS, INTENTS, Span, spans_from_tags, words

BASE_MODEL = "indobenchmark/indobert-base-p1"  # public, MIT licence
# The main branch only has a pickle checkpoint, which torch rightly refuses to load safely.
# This revision is Hugging Face's own safetensors conversion of the same weights.
BASE_WEIGHTS_REVISION = "refs/pr/5"
MAX_LEN = 64


class ChatModel(nn.Module):
    def __init__(self, encoder: nn.Module):
        super().__init__()
        self.encoder = encoder
        hidden = encoder.config.hidden_size
        self.dropout = nn.Dropout(0.1)
        self.intent_head = nn.Linear(hidden, len(INTENTS))
        self.tag_head = nn.Linear(hidden, len(BIO_TAGS))

    def forward(self, input_ids, attention_mask):
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        hidden = self.dropout(hidden)
        return self.intent_head(hidden[:, 0]), self.tag_head(hidden)


def encode(tokenizer, texts: list[str], word_labels: list[list[int]] | None = None):
    """Tokenize pre-split words; only each word's first subword keeps its tag (-100 = skip)."""
    split = [[w for w, _, _ in words(t)] or ["."] for t in texts]
    batch = tokenizer(
        split,
        is_split_into_words=True,
        truncation=True,
        max_length=MAX_LEN,
        padding=True,
        return_tensors="pt",
    )
    first_subword = []
    for i in range(len(texts)):
        ids, previous, row = batch.word_ids(i), None, []
        for word_id in ids:
            row.append(word_id if word_id is not None and word_id != previous else None)
            previous = word_id
        first_subword.append(row)
    if word_labels is not None:
        labels = [
            [-100 if w is None else word_labels[i][w] for w in row]
            for i, row in enumerate(first_subword)
        ]
        batch["tag_labels"] = torch.tensor(labels)
    return batch, first_subword


def save(model: ChatModel, tokenizer, out: Path, meta: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    save_file(model.state_dict(), out / "model.safetensors")
    model.encoder.config.save_pretrained(out)
    tokenizer.save_pretrained(out)
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def load(path: Path) -> tuple[ChatModel, object]:
    encoder = AutoModel.from_config(AutoConfig.from_pretrained(path))
    model = ChatModel(encoder)
    model.load_state_dict(load_file(path / "model.safetensors"))
    model.eval()
    return model, AutoTokenizer.from_pretrained(path)


@torch.no_grad()
def predict(model: ChatModel, tokenizer, texts: list[str]) -> list[dict]:
    """Intent probabilities and entity spans (character offsets) for each message."""
    batch, first_subword = encode(tokenizer, texts)
    intent_logits, tag_logits = model(batch["input_ids"], batch["attention_mask"])
    intent_probs = intent_logits.softmax(-1)
    tag_probs = tag_logits.softmax(-1)

    results = []
    for i, text in enumerate(texts):
        n_words = len(words(text))
        tags, scores = ["O"] * n_words, [1.0] * n_words
        for position, word_id in enumerate(first_subword[i]):
            if word_id is not None:
                score, tag = tag_probs[i, position].max(-1)
                tags[word_id], scores[word_id] = BIO_TAGS[tag], float(score)
        spans = spans_from_tags(text, tags)
        results.append(
            {
                "text": text,
                "intent": INTENTS[int(intent_probs[i].argmax())],
                "intent_probs": {
                    name: float(p) for name, p in zip(INTENTS, intent_probs[i], strict=True)
                },
                "entities": [entity(text, s, words(text), scores) for s in spans],
            }
        )
    return results


def entity(text: str, span: Span, word_list, scores) -> dict:
    inside = [
        scores[j] for j, (_, s, e) in enumerate(word_list) if s >= span.start and e <= span.end
    ]
    return {
        "start": span.start,
        "end": span.end,
        "label": span.label,
        "text": span.text(text),
        "score": sum(inside) / len(inside),
    }

"""Label schema and the bracket syntax used to write labelled messages.

A labelled message marks each entity inline, so a person can read and write it:

    mau [2 gelas|QTY] [es kopi susu|PRODUCT] [less sugar|VARIANT] ya, ambil [jam 3|TIME]

`parse` turns that into the plain text plus character spans; `word_tags` turns the spans
into one BIO tag per word, which is what the token-classification head learns.
"""

import re
from dataclasses import dataclass, field

# One intent per message. When a message mixes several, the one that needs action wins:
# "halo kak, mau pesan latte" is an order, not a greeting.
INTENTS = ("greeting", "order", "question", "complaint", "thanks")

ENTITIES = ("PRODUCT", "QTY", "VARIANT", "TIME")
BIO_TAGS = ("O", *(f"{prefix}-{name}" for name in ENTITIES for prefix in ("B", "I")))
TAG_ID = {tag: i for i, tag in enumerate(BIO_TAGS)}
INTENT_ID = {name: i for i, name in enumerate(INTENTS)}

# Words are runs of letters/digits, or a single punctuation mark. The model's subword
# tokenizer then splits each word further; only a word's first subword carries its tag.
WORD = re.compile(r"\w+|[^\w\s]")
MARK = re.compile(r"\[([^\[\]|]+)\|([A-Z]+)\]")


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    label: str

    def text(self, message: str) -> str:
        return message[self.start : self.end]


@dataclass
class Example:
    text: str
    intent: str
    spans: list[Span] = field(default_factory=list)


def parse(marked: str, intent: str) -> Example:
    """Strip `[text|LABEL]` marks, keeping where each entity sits in the plain text."""
    if intent not in INTENT_ID:
        raise ValueError(f"unknown intent {intent!r}")
    out, spans, pos = [], [], 0
    length = 0
    for m in MARK.finditer(marked):
        before = marked[pos : m.start()]
        out.append(before)
        length += len(before)
        value, label = m.group(1), m.group(2)
        if label not in ENTITIES:
            raise ValueError(f"unknown entity {label!r} in {marked!r}")
        spans.append(Span(length, length + len(value), label))
        out.append(value)
        length += len(value)
        pos = m.end()
    out.append(marked[pos:])
    text = "".join(out)
    if "[" in text or "]" in text:
        raise ValueError(f"unbalanced mark in {marked!r}")
    return Example(text, intent, spans)


def words(text: str) -> list[tuple[str, int, int]]:
    """Split text into (word, start, end)."""
    return [(m.group(), m.start(), m.end()) for m in WORD.finditer(text)]


def word_tags(text: str, spans: list[Span]) -> list[str]:
    """One BIO tag per word: B- on the first word a span touches, I- on the rest.

    A word that only partly overlaps a span ("kopinya" under "kopi") joins the span, so
    entities always cover whole words.
    """
    tags, seen = [], set()
    for _, start, end in words(text):
        span = next((s for s in spans if start < s.end and end > s.start), None)
        if span is None:
            tags.append("O")
            continue
        tags.append(("I-" if span in seen else "B-") + span.label)
        seen.add(span)
    return tags


def spans_from_tags(text: str, tags: list[str]) -> list[Span]:
    """Rebuild character spans from per-word BIO tags (the inverse of word_tags).

    A stray I- tag with no B- before it starts a new span, so a model that misses the
    first word of an entity still reports the rest of it.
    """
    spans: list[Span] = []
    current: list | None = None  # [start, end, label]
    for (_, start, end), tag in zip(words(text), tags, strict=True):
        if tag == "O":
            if current:
                spans.append(Span(*current))
            current = None
            continue
        prefix, label = tag.split("-", 1)
        if prefix == "I" and current and current[2] == label:
            current[1] = end
        else:
            if current:
                spans.append(Span(*current))
            current = [start, end, label]
    if current:
        spans.append(Span(*current))
    return spans


def read_examples(path) -> list[Example]:
    """Read `<intent> <marked message>` lines; blank lines and # comments are skipped.

    The intent is the first word, so a tab or any run of spaces separates the two.
    """
    examples = []
    with open(path, encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            try:
                intent, marked = line.split(None, 1)
                examples.append(parse(marked.strip(), intent.strip()))
            except ValueError as err:
                raise ValueError(f"{path}:{number}: {err}") from err
    return examples

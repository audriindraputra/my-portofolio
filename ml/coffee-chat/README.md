# Coffee chat: intent + entity model

A small NLP model that reads chat messages sent to **Kopi Rintik**, a coffee shop invented
for this portfolio. For each message it predicts:

- the **intent**: `greeting`, `order`, `question`, `complaint` or `thanks`
- the **entities**: `PRODUCT`, `QTY`, `VARIANT` (size, sugar, ice, milk, shots) and `TIME`

It is one public [IndoBERT](https://huggingface.co/indobenchmark/indobert-base-p1) encoder
(MIT licence) with two heads, one for the intent and one for per-word BIO tags, fine-tuned
on CPU on synthetic messages. The training data is generated from templates; the test set
(`data/test.txt`) is hand-written separately, with different phrasing and menu items the
generator never produces.

Everything here (menu, data, labels, code) was written from scratch for this portfolio
and has no connection to any employer's data, labels or models.

## Run it

This folder has its own environment, separate from the website (CPU-only PyTorch, ~1 GB).

```bash
cd ml/coffee-chat
uv sync                                   # CPU-only torch + transformers into .venv
uv run python -m coffee_chat.generate     # artifacts/train.tsv (2,000 messages)
uv run python -m coffee_chat.train        # artifacts/model/ (about 10 min on a laptop CPU)
uv run python -m coffee_chat.evaluate     # results/ + the site's demo data module
uv run python -m coffee_chat.predict "kak mau 2 kopi aren less sugar, ambil jam 4"
uv run pytest
```

`predict` takes any sentence, not only the demo's examples. Run it with no argument to type
messages one per line.

## Files

| Path | What it is |
| --- | --- |
| `coffee_chat/labels.py` | Intents, entity types, the `[text\|LABEL]` syntax, BIO tagging |
| `coffee_chat/generate.py` | Menu, message templates and chat-style noise (slang, typos) |
| `coffee_chat/model.py` | The two-headed model, tokenization, save/load, prediction |
| `coffee_chat/train.py` | Fine-tuning loop |
| `coffee_chat/evaluate.py` | Scores on the test set, writes `results/` and the site data |
| `coffee_chat/predict.py` | Run the model on any text |
| `data/test.txt` | Hand-written, held-out test messages |
| `results/` | Metrics and every test prediction from the last evaluation |

`artifacts/` (generated data and weights) is not committed; the commands above rebuild it.
The website never runs the model: `evaluate` stores its real outputs in
`app/static/js/explainers/coffee-chat-data.js`, which the demo replays.

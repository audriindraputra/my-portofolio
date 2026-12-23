"""Fine-tune IndoBERT on the synthetic messages, on CPU.

python -m coffee_chat.generate
python -m coffee_chat.train               # writes artifacts/model/
"""

import argparse
import random
import time
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

from .labels import INTENT_ID, TAG_ID, read_examples, word_tags
from .model import BASE_MODEL, BASE_WEIGHTS_REVISION, ChatModel, encode, save


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data", type=Path, default=Path(__file__).resolve().parents[1] / "artifacts" / "train.tsv"
    )
    parser.add_argument(
        "--out", type=Path, default=Path(__file__).resolve().parents[1] / "artifacts" / "model"
    )
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=4e-5)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--threads", type=int, default=max(1, (torch.get_num_threads())))
    args = parser.parse_args()

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)

    examples = read_examples(args.data)
    texts = [ex.text for ex in examples]
    intents = [INTENT_ID[ex.intent] for ex in examples]
    tags = [[TAG_ID[t] for t in word_tags(ex.text, ex.spans)] for ex in examples]

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    encoder = AutoModel.from_pretrained(
        BASE_MODEL, revision=BASE_WEIGHTS_REVISION, use_safetensors=True
    )
    model = ChatModel(encoder)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    steps = args.epochs * -(-len(examples) // args.batch_size)
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * steps), steps)
    loss_fn = nn.CrossEntropyLoss(ignore_index=-100)

    order = list(range(len(examples)))
    started = time.time()
    for epoch in range(1, args.epochs + 1):
        random.shuffle(order)
        model.train()
        total = 0.0
        for start in range(0, len(order), args.batch_size):
            idx = order[start : start + args.batch_size]
            batch, _ = encode(tokenizer, [texts[i] for i in idx], [tags[i] for i in idx])
            intent_logits, tag_logits = model(batch["input_ids"], batch["attention_mask"])
            # The two tasks share one encoder, so their losses are simply added.
            loss = loss_fn(intent_logits, torch.tensor([intents[i] for i in idx])) + loss_fn(
                tag_logits.flatten(0, 1), batch["tag_labels"].flatten()
            )
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            total += loss.item() * len(idx)
        elapsed = time.time() - started
        print(f"epoch {epoch}: loss {total / len(order):.4f} ({elapsed / 60:.1f} min)", flush=True)

    save(
        model,
        tokenizer,
        args.out,
        {
            "base_model": BASE_MODEL,
            "train_messages": len(examples),
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "learning_rate": args.lr,
            "seed": args.seed,
            "train_minutes": round((time.time() - started) / 60, 1),
        },
    )
    print(f"saved to {args.out}")


if __name__ == "__main__":
    main()

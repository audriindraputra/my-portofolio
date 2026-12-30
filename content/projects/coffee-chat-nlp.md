title: Reading coffee orders from chat
kind: Machine learning
summary: A fine-tuned IndoBERT model that reads informal Indonesian chat messages to a coffee shop, works out what each customer wants, and pulls out the product, quantity, variant and pickup time as structured data.
stack: [IndoBERT, PyTorch, Hugging Face Transformers, Python]
date: 2026-12-23
explainer: coffee-chat
featured: 3
card_summary: "Reads informal Indonesian chat, works out what the customer wants, and turns it into a structured order."
card_stack: [IndoBERT, PyTorch, Transformers, Python]
glance:
  problem: "Chat orders are short, informal and full of typos, and someone has to read and retype every one."
  my_part: "A personal demo of the kind of NLP work I do professionally, with its own data and model, built with help from AI."
  solution: "One fine-tuned IndoBERT model reads both the intent and the order details, and flags unsure messages for a person."
preview_alt: "Customer chat messages with the products, sizes and quantities the model marked in each one."

## The problem

Small shops take a large share of their orders through chat. The messages are short,
informal and full of slang and typos: *"mo psn 2 kopi aren less sugar y, ambil jam 3"*.
Someone has to read every one, decide whether it is an order, a question or a complaint,
and retype the order into the till, which is slow and easy to get wrong at the morning
rush.

The goal is a model that turns each message into a structured record: what the customer
wants, and the details an app needs to act on it.

Kopi Rintik is an invented coffee shop. The menu, data, labels and code were all written
from scratch for this portfolio, and the model is fine-tuned from a public base model. None
of it comes from an employer.

## What the model predicts

Each message gets two answers from one pass of the model.

**The intent**, one per message:

| Intent | Example |
| --- | --- |
| Greeting | *halo kak, selamat pagi* |
| Order | *mau 2 gelas kopi aren less sugar ya* |
| Question | *affogato harganya berapa kak?* |
| Complaint | *kok es kopi susunya kemanisan banget* |
| Thanks | *makasih banyak kak* |

When a message mixes several, the one that needs action wins: *"halo kak, mau pesan
latte"* is an order, not a greeting.

**The entities**, the details worth extracting:

| Entity | Covers | Examples |
| --- | --- | --- |
| Product | anything on, or plausibly on, the menu | *kopi aren*, *croffle*, *cold brew* |
| Quantity | the number, with its unit | *2 gelas*, *satu*, *selusin* |
| Variant | size, sugar, ice, milk, extra shots | *less sugar*, *susu kedelai*, *large* |
| Time | when to pick up or deliver | *jam 3*, *abis isya*, *besok pagi* |

A short rule then groups an order's entities into line items: a product takes the quantity
just before it and the quantity and variants after it.

## Data: generated for training, hand-written for testing

There is no public dataset of Indonesian coffee-shop chats, so the training data is
generated. A script builds **2,000 messages** (400 per intent) from templates and a
small menu, then roughens them the way people type in chat: slang (*mau* → *mo*, *saya* →
*aku*), dropped letters, swapped letters, no capitals, missing punctuation. The labels come
for free, because the generator knows where it put each entity. Messages are written in a
bracket syntax a person can read:

```text
order  mau [2 gelas|QTY] [kopi susu|PRODUCT] [less sugar|VARIANT], ambil [jam 3|TIME]
```

The risk with generated data is a model that learns the templates instead of the task, and
scores well only on more of the same. So the test set is written separately, by hand:
**139 messages** with different phrasing, **11 menu items the generator never
uses** (*kopi aren*, *affogato*, *cold brew*, *taro latte*, *pisang goreng*, *croffle*,
...), new variants (*susu kedelai*, *no sugar*) and new ways to say a time (*abis isya*,
*lusa*). A unit test checks that no test message appears in the generated data.

## The model

The base is [IndoBERT](https://huggingface.co/indobenchmark/indobert-base-p1), a public
BERT model pre-trained on Indonesian text. It already knows the language, so it needs only
a little task data. On top of it sit two small output layers:

- an **intent head** that reads the whole message and picks one of the five intents
- a **tagging head** that labels each word as the beginning of an entity, inside one, or
  outside any (BIO tagging)

Both share one encoder and train together, with their two losses added. One pass answers
both questions, and each task helps the other: a message that names a product and a
quantity is more likely to be an order.

IndoBERT splits words into sub-word pieces, so only each word's first piece carries a tag;
the rest are ignored in the loss. Training ran for 4 epochs on a laptop CPU, in under
40 minutes and with no GPU.

## Results

Scored on the hand-written test set, which the model never saw:

| Measure | Score |
| --- | --- |
| Intent accuracy | 95% (132 of 139) |
| Intent macro F1 | 0.95 |
| Entity F1, exact match | 0.84 |
| Mentions of unseen menu items found | 85% (33 of 39) |
| Messages fully correct, intent and every entity | 112 of 139 |

| Entity | F1 | Mentions in the test set |
| --- | --- | --- |
| Product | 0.89 | 61 |
| Quantity | 0.85 | 25 |
| Variant | 0.73 | 25 |
| Time | 0.86 | 10 |

An entity counts only when its words and its label both match the hand-written label
exactly, so a product found as *kopi* instead of *kopi aren* is a miss.

### Where it goes wrong

- **Variants written in new ways.** Variant is the weakest label. Phrases the generator
  never used, such as *gak pake es* ("no ice") or *gulanya dipisah* ("sugar on the side"),
  get cut short or split in two.
- **New two-word items split in half.** *taro latte* can come out as two products, *taro*
  and *latte*. The model knows each word can belong to a product, but has never seen the
  pair together.
- **Greetings that sound like goodbyes.** *selamat sore, semoga harinya menyenangkan*
  ("good afternoon, have a nice day") is read as thanks. The training greetings are short,
  and well-wishing only appears in the thanks templates.
- **An order phrased as a question.** *min order selusin donat buat lusa bisa?* ("can I
  order a dozen doughnuts for the day after tomorrow?") is read as a question.

Most intent mistakes are between greeting and thanks (4 of the 7), which makes sense:
both are short pleasantries with no details to extract. The demo's confusion matrix lists
the messages behind each mistake.

### A safety net: unsure means ask a person

A model that is right 81% of the time on whole messages should not act alone on every
message. But its confidence is a useful warning sign: every correct entity scored at
least 78%, while the median wrong one scored 77%. So the app follows one rule: **if the
intent or any entity is under 80% sure, a person checks the message** before anything
happens.

| With the 80% rule | Result |
| --- | --- |
| Messages sent to a person | 19 of 139 (14%) |
| Mistakes caught | 17 of 27 |
| Flagged messages that were right anyway | 2 |
| Messages handled automatically that are fully correct | 110 of 120 (92%, up from 81%) |

The other 10 mistakes were confidently wrong, such as reading "good afternoon, have a nice
day" as thanks at 89%. No threshold catches those; only better training data does, which
is what the hand-written test set is for.

The demo above shows every test message and the model's answer, mistakes included.

## Design decisions

- **Hand-written test set, kept apart.** The score is only worth something if the test
  measures the task, not the templates. Writing the test set by hand, with new phrasing
  and unseen menu items, is what makes the score honest.
- **One model, two heads.** A separate classifier and tagger would mean two models to
  train, ship and keep in step. One encoder with two heads is cheaper to run and lets the
  tasks share what they learn.
- **Whole-word entities.** Indonesian often attaches suffixes (*kopinya*, "the coffee").
  Entities always cover whole words, so the output never cuts a word in half, and the score
  compares whole words.
- **A person in the loop.** Rather than chase a perfect score, the app acts only when the
  model is sure and asks a person otherwise. The threshold is a business choice: lower
  it and fewer messages wait for a person, but more mistakes slip through.
- **Stored outputs, not a live model.** This portfolio is static HTML with no server, and
  the model is about 500 MB. Rather than fake it with rules in the browser, the demo
  replays the real model's outputs on the held-out messages.

## Limits and next steps

- Generated messages are narrower than real chat. A real deployment would label a few
  hundred real messages, retrain, and keep the hand-written test set growing.
- One intent per message. A message that both complains and orders again gets only one.
- The model finds products but does not check them against a menu. An app would match
  each product to a menu item next, with fuzzy matching for typos, and ask the customer
  when nothing matches.
- The line-item rule is simple, and a long order with variants far from their product can
  attach them to the wrong item.

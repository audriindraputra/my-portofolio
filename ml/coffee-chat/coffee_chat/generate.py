"""Generate the synthetic training set: chat messages to a fictional coffee shop, Kopi Rintik.

Every message is built from templates and a small menu, then roughened the way people
really type in chat: slang, dropped words, typos, no capitals. The hand-written test set in
data/test.tsv uses different phrasing and menu items that never appear here, so the test
score measures whether the model learned the task rather than the templates.

    python -m coffee_chat.generate            # writes artifacts/train.tsv
"""

import argparse
import random
import re
from pathlib import Path

from .labels import INTENTS, MARK, parse

# ---------- the menu (training items only; data/test.tsv adds unseen ones) ----------
DRINKS = [
    "kopi susu", "es kopi susu", "americano", "es americano", "cappuccino", "latte",
    "caffe latte", "kopi tubruk", "v60", "flat white", "mocha", "caramel macchiato",
    "espresso", "matcha latte", "red velvet", "coklat panas", "es coklat", "teh tarik",
    "lemon tea", "es teh manis", "thai tea", "chocolate frappe", "kopi hitam", "long black",
]  # fmt: skip
FOOD = [
    "croissant", "roti bakar", "banana bread", "donat", "kentang goreng", "nasi goreng",
    "cheesecake", "brownies", "sandwich tuna", "cireng", "roti srikaya", "waffle",
]  # fmt: skip
VARIANT_GROUPS = {
    "sugar": ["less sugar", "tanpa gula", "gula dikit", "normal sugar", "extra manis",
              "setengah manis", "gula aren"],
    "ice": ["less ice", "tanpa es", "es dikit"],
    "shot": ["extra shot", "double shot"],
    "milk": ["oat milk", "susu oat", "almond milk"],
    "size": ["size large", "large", "medium", "small", "ukuran besar", "ukuran kecil", "regular"],
    "temperature": ["panas", "hangat", "dingin", "hot", "ice"],
}  # fmt: skip
DRINK_VARIANTS = [v for group in VARIANT_GROUPS.values() for v in group]
FOOD_VARIANTS = ["extra keju", "pakai keju", "pedas", "gak pedas", "setengah matang", "hangat"]
QTY = [
    "1", "2", "3", "4", "5", "satu", "dua", "tiga", "empat", "lima", "segelas", "sebiji",
    "sepotong", "2 gelas", "3 gelas", "dua gelas", "1 cup", "2 cup", "2 porsi", "satu porsi",
    "2x", "3 pcs", "sebungkus", "2 bungkus", "selusin", "4 cup",
]  # fmt: skip
TIME = [
    "jam 3", "jam 10", "jam 3 sore", "jam 7 malam", "jam 08.30", "pukul 14.00", "nanti siang",
    "nanti sore", "besok pagi", "besok jam 9", "10 menit lagi", "setengah jam lagi", "sekarang",
    "habis maghrib", "sejam lagi", "siang ini", "15 menit lagi", "jam 12 siang", "pukul 9 pagi",
]  # fmt: skip

GREETINGS = [
    "halo", "hai", "hai kak", "halo min", "pagi", "selamat pagi", "siang kak", "sore",
    "selamat malam", "malam min", "permisi", "assalamualaikum", "halo, apa kabar?", "hallo",
    "hi", "hey kak", "selamat siang kak", "halo selamat sore", "pagi kak", "hai admin",
]  # fmt: skip
CLOSINGS = [
    "makasih kak", "terima kasih", "thanks", "thank you min", "oke makasih", "sip kak",
    "siap, ditunggu ya", "mantap, makasih banyak", "oke kak", "terima kasih, sampai jumpa",
    "dadah", "see you", "sukses terus ya", "thx", "makasih banyak ya kak", "oke siap",
    "baik, terima kasih", "sip, ditunggu", "makasih min",
]  # fmt: skip


def e(text: str, label: str) -> str:
    return f"[{text}|{label}]"


def pick(rng: random.Random, items, p: float = 1.0) -> str:
    return rng.choice(items) if rng.random() < p else ""


def join(*parts: str) -> str:
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()


def item(rng: random.Random) -> str:
    """One ordered item: a product plus an optional quantity and variants, in any order."""
    food = rng.random() < 0.3
    product = e(rng.choice(FOOD if food else DRINKS), "PRODUCT")
    variants = FOOD_VARIANTS if food else DRINK_VARIANTS
    qty = e(rng.choice(QTY), "QTY") if rng.random() < 0.65 else ""
    var = [e(v, "VARIANT") for v in rng.sample(variants, rng.choice([0, 0, 1, 1, 2]))]
    var_text = rng.choice([" ", ", ", " yang "]).join(var) if var else ""
    if var and rng.random() < 0.3:
        var_text = rng.choice(["yang ", "pakai ", "", "tapi "]) + var_text
    order = rng.random()
    if order < 0.55:
        return join(qty, product, var_text)
    if order < 0.85:
        return join(product, qty, var_text)
    return join(product, var_text, qty)


def items(rng: random.Random) -> str:
    n = rng.choice([1, 1, 1, 2, 2, 3])
    parts = [item(rng) for _ in range(n)]
    if n == 1:
        return parts[0]
    glue = rng.choice([" sama ", " dan ", ", ", " + ", " terus "])
    return glue.join(parts[:-1]) + rng.choice([" dan ", " sama ", ", "]) + parts[-1]


def when(rng: random.Random) -> str:
    verb = rng.choice(["ambil", "diambil", "buat", "untuk", "antar", "dianter", "siapin", "pickup"])
    return join(verb, e(rng.choice(TIME), "TIME"))


def order(rng: random.Random) -> str:
    lead = rng.choice([
        "mau pesan", "saya mau order", "aku pesen", "pesan", "order", "minta", "tolong buatin",
        "bikinin", "boleh pesan", "saya pesan", "mau", "pengen", "bisa pesan", "kak aku mau",
        "saya mau beli", "beli", "pesen", "tolong siapkan", "aku mau order", "",
    ])  # fmt: skip
    roll = rng.random()
    if roll < 0.12:  # an order with no details yet
        body = rng.choice([
            "bolehkah saya memesan?", "mau pesan dong", "saya mau order kak", "pesan ya",
            "mau pesen", "bisa order?", "aku mau pesan", "boleh order sekarang?",
            "mau pesan buat " + e(rng.choice(TIME), "TIME"), "saya mau beli kopi",
        ])  # fmt: skip
    elif roll < 0.22:  # adding to an order
        body = join(rng.choice(["tambah", "sekalian", "tambahin", "nambah"]), items(rng))
    else:
        body = join(lead, items(rng), when(rng) if rng.random() < 0.35 else "")
    tail = pick(rng, ["ya", "ya kak", "kak", "dong", "pls", "ditunggu", "makasih", "ya min"], 0.5)
    head = pick(rng, GREETINGS, 0.15)
    return join(head + ("," if head and rng.random() < 0.5 else ""), body, tail)


def question(rng: random.Random) -> str:
    product = e(rng.choice(DRINKS + FOOD), "PRODUCT")
    other = e(rng.choice(DRINKS), "PRODUCT")
    variant = e(rng.choice(DRINK_VARIANTS), "VARIANT")
    body = rng.choice([
        f"{product} berapa?", f"harga {product} berapa", f"{product} berapaan kak",
        f"{product} masih ada?", f"{product} ready gak?", f"ada {product} ga kak",
        f"{product} bisa {variant}?", f"bisa pakai {variant} ga", f"{variant} nambah berapa?",
        "buka jam berapa?", "tutup jam berapa kak", "wifinya apa ya", "ada promo hari ini?",
        "bisa bayar pakai qris?", "lokasinya di mana kak", "bisa delivery?", "parkir ada gak",
        f"{product} itu manis gak?", f"bedanya {product} sama {other} apa?",
        f"kalau pesan {e(rng.choice(TIME), 'TIME')} masih bisa?", "menu yang paling laris apa?",
        "ada yang non kopi?", f"{product} ukuran {variant} berapa ml?", "minimal order berapa?",
        f"{product} pakai susu apa?", "bisa reservasi tempat?", f"{product} enak gak kak?",
        "ada menu baru?", f"harga {product} yang {variant} berapa?", "hari minggu buka?",
        f"{product} bisa dibungkus?", "ongkirnya berapa?", "ada colokan gak?",
    ])  # fmt: skip
    head = pick(rng, GREETINGS + ["mau tanya", "permisi mau tanya", "kak"], 0.2)
    return join(head + ("," if head and rng.random() < 0.5 else ""), body)


def complaint(rng: random.Random) -> str:
    product = e(rng.choice(DRINKS + FOOD), "PRODUCT")
    other = e(rng.choice(DRINKS + FOOD), "PRODUCT")
    group = rng.choice([g for g in VARIANT_GROUPS.values() if len(g) > 2])
    v1, v2 = (e(v, "VARIANT") for v in rng.sample(group, 2))
    body = rng.choice([
        f"{product} saya kemanisan", f"{product}nya terlalu pahit", f"kok {product}nya dingin",
        "pesanan saya belum datang", "udah nunggu lama kok belum jadi",
        f"saya pesan {v1} tapi dapetnya {v2}", f"salah pesanan, saya pesan {product} bukan {other}",
        f"{product}nya basi", "gelasnya bocor", "kasirnya jutek banget", "lama banget sih",
        f"pesanan kurang {e(rng.choice(QTY), 'QTY')} {product}", "esnya kebanyakan",
        f"rasa {product} beda dari biasanya", f"{product} keras kayak batu", "mejanya kotor",
        "kecewa sama pelayanannya", f"kenapa {product} saya gak ada", "kok mahal banget",
        f"{product}nya tumpah semua", "ini kok rasanya hambar", "dari tadi gak dibales",
        f"minta {v1} tapi tetep {v2}", f"{product} gosong", "pesanan saya ketuker",
    ])  # fmt: skip
    head = pick(rng, ["kak", "min", "halo", "maaf", "permisi"], 0.2)
    tail = pick(rng, ["😡", "!!", "gimana nih", "tolong dicek", "kecewa", "ya ampun"], 0.3)
    return join(head + ("," if head and rng.random() < 0.5 else ""), body, tail)


def thanks(rng: random.Random) -> str:
    body = rng.choice(CLOSINGS)
    if rng.random() < 0.15:
        product = e(rng.choice(DRINKS + FOOD), "PRODUCT")
        body = join(body, rng.choice([f"{product}nya enak banget", f"{product} mantap"]))
    return join(body, pick(rng, ["🙏", "😊", "👍", "ya", "!"], 0.3))


def greeting(rng: random.Random) -> str:
    body = rng.choice(GREETINGS)
    return join(body, pick(rng, ["kak", "min", "admin", "😊", "!", "semua"], 0.25))


BUILDERS = {
    "greeting": greeting,
    "order": order,
    "question": question,
    "complaint": complaint,
    "thanks": thanks,
}

# ---------- roughening: how people actually type in chat ----------
SLANG = {
    "saya": ["aku", "sy", "gw", "saya"],
    "mau": ["mo", "pengen", "mau", "mw"],
    "gak": ["ga", "gk", "nggak", "engga"],
    "ga": ["gak", "gk", "nggak"],
    "kak": ["ka", "kakak", "kk", "kak"],
    "ya": ["yaa", "y", "yah", "ya"],
    "terima": ["trima", "terima"],
    "makasih": ["mksh", "makasi", "trims", "makasih"],
    "berapa": ["brp", "berapaan", "berapa"],
    "pesan": ["pesen", "psn", "pesan"],
    "tolong": ["tlg", "tolong"],
    "sudah": ["udah", "udh"],
    "udah": ["udh", "dah", "udah"],
    "belum": ["blm", "belom"],
    "banget": ["bgt", "bngt", "banget"],
    "dong": ["donk", "dong"],
    "halo": ["haloo", "hallo", "halo"],
    "kok": ["koq", "kok"],
}


def typo(rng: random.Random, word: str) -> str:
    if len(word) < 4 or not word.isalpha():
        return word
    i = rng.randrange(1, len(word) - 1)
    kind = rng.random()
    if kind < 0.4:  # swap neighbours
        return word[:i] + word[i + 1] + word[i] + word[i + 2 :]
    if kind < 0.7:  # drop a letter
        return word[:i] + word[i + 1 :]
    return word[:i] + word[i] + word[i:]  # double a letter


def roughen_plain(rng: random.Random, text: str) -> str:
    out = []
    for word in re.split(r"(\s+)", text):
        low = word.lower()
        if low in SLANG and rng.random() < 0.35:
            word = rng.choice(SLANG[low])
        elif rng.random() < 0.05:
            word = typo(rng, word)
        out.append(word)
    return "".join(out)


def roughen(rng: random.Random, marked: str) -> str:
    """Slang and typos outside entities; rarer typos inside, keeping the marks intact."""
    pieces, pos = [], 0
    for m in MARK.finditer(marked):
        pieces.append(roughen_plain(rng, marked[pos : m.start()]))
        value = m.group(1)
        if rng.random() < 0.08:
            value = " ".join(typo(rng, w) for w in value.split(" "))
        pieces.append(e(value, m.group(2)))
        pos = m.end()
    pieces.append(roughen_plain(rng, marked[pos:]))
    text = "".join(pieces)

    case = rng.random()
    if case < 0.3:
        text = text[:1].upper() + text[1:]
    elif case < 0.33:
        text = text.upper()
    if rng.random() < 0.25:
        text = text.rstrip("?!. ")
    return text


def generate(per_intent: int, seed: int) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    rows: list[tuple[str, str]] = []
    for intent in INTENTS:
        seen: set[str] = set()
        tries = 0
        while len(seen) < per_intent and tries < per_intent * 50:
            tries += 1
            marked = roughen(rng, BUILDERS[intent](rng))
            plain = parse(marked, intent).text.lower()
            if plain and plain not in seen:
                seen.add(plain)
                rows.append((intent, marked))
    rng.shuffle(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--per-intent", type=int, default=400)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--out", type=Path, default=Path(__file__).resolve().parents[1] / "artifacts" / "train.tsv"
    )
    args = parser.parse_args()

    rows = generate(args.per_intent, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as fh:
        fh.write("# Synthetic training data, generated by coffee_chat.generate. Do not edit.\n")
        for intent, marked in rows:
            fh.write(f"{intent}\t{marked}\n")
    counts = {i: sum(1 for r in rows if r[0] == i) for i in INTENTS}
    print(f"wrote {len(rows)} messages to {args.out}: {counts}")


if __name__ == "__main__":
    main()

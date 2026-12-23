from coffee_chat.evaluate import to_record
from coffee_chat.generate import generate
from coffee_chat.labels import Span, parse, read_examples, spans_from_tags, word_tags


def test_parse_keeps_entity_offsets():
    ex = parse("mau [2 gelas|QTY] [kopi aren|PRODUCT] ya", "order")
    assert ex.text == "mau 2 gelas kopi aren ya"
    assert [(s.text(ex.text), s.label) for s in ex.spans] == [
        ("2 gelas", "QTY"),
        ("kopi aren", "PRODUCT"),
    ]


def test_bio_tags_round_trip():
    ex = parse("[es kopi susu|PRODUCT]nya [less sugar|VARIANT], ambil [jam 3|TIME]", "order")
    tags = word_tags(ex.text, ex.spans)
    assert tags == ["B-PRODUCT", "I-PRODUCT", "I-PRODUCT", "B-VARIANT", "I-VARIANT", "O", "O"] + [
        "B-TIME",
        "I-TIME",
    ]
    # "susunya" joins the product span, so spans always cover whole words.
    assert [s.text(ex.text) for s in spans_from_tags(ex.text, tags)] == [
        "es kopi susunya",
        "less sugar",
        "jam 3",
    ]


def test_stray_inside_tag_starts_a_span():
    assert spans_from_tags("dua latte", ["I-QTY", "B-PRODUCT"]) == [
        Span(0, 3, "QTY"),
        Span(4, 9, "PRODUCT"),
    ]


def test_order_record_groups_line_items():
    def ent(text, label):
        return {"text": text, "label": label}

    entities = [
        ent("2", "QTY"),
        ent("kopi aren", "PRODUCT"),
        ent("less sugar", "VARIANT"),
        ent("croffle", "PRODUCT"),
        ent("1", "QTY"),
        ent("jam 3", "TIME"),
    ]
    assert to_record(entities, "order") == {
        "intent": "order",
        "items": [
            {"product": "kopi aren", "qty": "2", "variants": ["less sugar"]},
            {"product": "croffle", "qty": "1"},
        ],
        "pickup": "jam 3",
    }


def test_test_set_is_held_out_from_training():
    test = read_examples("data/test.txt")
    train_texts = {text.lower() for _, text in ((i, parse(m, i).text) for i, m in generate(400, 7))}
    assert not [ex.text for ex in test if ex.text.lower() in train_texts]

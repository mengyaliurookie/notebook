import datetime as dt

from blog.loader import infer_summary, parse_front_matter, parse_date, slugify


def test_slugify_basic():
    assert slugify("Hello World") == "hello-world"
    assert slugify("  __A__B__  ") == "a-b"


def test_parse_front_matter():
    text = "---\nTitle: X\nDate: 2026-01-01\n---\n\nBody\n"
    meta, body = parse_front_matter(text)
    assert meta["title"] == "X"
    assert meta["date"] == "2026-01-01"
    assert body.startswith("Body")


def test_parse_date():
    assert parse_date("2026-01-01") == dt.date(2026, 1, 1)
    assert parse_date("2026/01/02") == dt.date(2026, 1, 2)
    assert parse_date("bad") is None


def test_infer_summary():
    assert infer_summary("\n\nHello\nWorld\n") == "Hello"


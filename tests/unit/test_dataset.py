from collections import Counter
from services.tools.catalog_tools import CATALOG, categories, list_books

def test_catalog_is_about_350_books():
    assert 340 <= len(CATALOG) <= 360

def test_unique_ids_and_required_fields():
    for b in CATALOG.values():
        assert all(b.get(k) for k in ("biblio_id", "title", "author", "call_number", "location", "category", "abstract"))
        assert b["status"] in ("tersedia", "dipinjam")

def test_kaggle_books_have_metadata():
    kg = [b for b in CATALOG.values() if b.get("source") == "goodbooks-10k"]
    assert len(kg) >= 280
    assert all(b["year"] and 3.5 <= b["rating"] <= 5 and b["ratings_count"] > 0 for b in kg)

def test_no_duplicate_titles():
    c = Counter(b["title"].lower() for b in CATALOG.values())
    assert max(c.values()) == 1

def test_sort_popular_and_categories():
    items = list_books(sort="populer", per_page=5)["items"]
    counts = [b.get("ratings_count") or 0 for b in items]
    assert counts == sorted(counts, reverse=True)
    assert len(categories()) >= 15

def test_every_kaggle_book_is_traceable():
    kg = [b for b in CATALOG.values() if b.get("source") == "goodbooks-10k"]
    for b in kg:
        assert b["goodreads_book_id"] and b["goodbooks_book_id"]
        assert b["source_url"] == f"https://www.goodreads.com/book/show/{b['goodreads_book_id']}"
    assert len({b["goodreads_book_id"] for b in kg}) == len(kg)

def test_core_books_are_not_labelled_as_kaggle():
    core = [b for b in CATALOG.values() if b.get("source") != "goodbooks-10k"]
    assert len(core) == 66 and not any(b.get("source_url") for b in core)

def test_dataset_card_exists_and_states_license():
    from pathlib import Path
    doc = (Path(__file__).resolve().parents[2] / "docs" / "DATASET.md").read_text(encoding="utf-8")
    assert "CC BY-SA 4.0" in doc and "kaggle.com/datasets/zygmunt/goodbooks-10k" in doc

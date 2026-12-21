from services.tools.catalog_tools import CATALOG, categories, list_books, stats

def test_catalog_has_50_plus_books():
    assert len(CATALOG) >= 60
    assert all(b.get("category") for b in CATALOG.values())

def test_list_books_filters_and_paging():
    r = list_books(category="Keamanan Siber")
    assert r["total"] >= 4 and all(b["category"] == "Keamanan Siber" for b in r["items"])
    assert len(list_books(per_page=10)["items"]) == 10
    assert list_books(status="dipinjam")["total"] == stats()["dipinjam"]
    assert list_books(q="stallings")["total"] >= 3

def test_categories_sum_to_total():
    assert sum(c["count"] for c in categories()) == stats()["total"]

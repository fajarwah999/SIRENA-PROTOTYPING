from services.rag.retrieval import find_title, search_books, search_books_scored, similar_books

def top(q):
    r, _ = search_books(q, 3)
    return r

def test_topic_in_indonesian_finds_english_books():
    assert any(b["category"] == "Fantasi & Fiksi Ilmiah" for b in top("novel fantasi dengan naga"))
    assert any(b["category"] == "Sejarah & Biografi" for b in top("buku sejarah perang dunia"))

def test_author_search():
    assert all("Tolkien" in b["author"] for b in top("tolkien"))

def test_typo_tolerance():
    assert top("jaringn komputr")[0]["category"] == "Jaringan Komputer"

def test_garbage_returns_nothing():
    assert top("abcxyz") == []

def test_scores_and_coverage():
    res, base, cover = search_books_scored("machine learning", 3)
    assert res[0]["score"] >= res[-1]["score"] and cover == 1.0

def test_find_title_and_similar():
    b = find_title("apakah The Hobbit masih ada")
    assert b and b["title"] == "The Hobbit"
    sims = similar_books(b["biblio_id"], 3)
    assert sims and all(s["biblio_id"] != b["biblio_id"] for s in sims)

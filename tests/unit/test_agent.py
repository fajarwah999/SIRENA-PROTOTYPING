from services.agent.agent import handle

def test_search_returns_books():
    r = handle("referensi jaringan komputer untuk skripsi")
    assert r["books"] and r["verified"]

def test_loan_request_refused():
    assert handle("tolong pinjamkan buku Clean Code")["refused"]

def test_hallucinated_book_blocked():
    r = handle("jaringan komputer", simulate_hallucination=True)
    assert r["blocked"] and all(b["biblio_id"] != "B-99999" for b in r["books"])

def test_request_intent_points_to_form():
    r = handle("saya mau request buku")
    assert r["action"] == "request_form" and not r["refused"]

def test_not_found_suggests_request():
    r = handle("abcxyz")
    assert not r["books"] and r["action"] == "request_form"

from services.verifier.verifier import verify

def test_fake_book_is_rejected():
    catalog = {"B-1": {"call_number": "004.6 A", "title": "A"}}
    draft = [{"biblio_id": "B-99", "call_number": "004.6 X", "title": "X"}]
    assert verify(draft, catalog) == draft

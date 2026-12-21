import pytest
from services.requests import store

@pytest.fixture(autouse=True)
def tmp_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "FILE", tmp_path / "requests.json")

def test_create_then_duplicate_adds_vote():
    res, d = store.create_request("Operating Systems: Three Easy Pieces", requester="Budi Santoso", contact="a@b.c")
    assert res == "created" and d["votes"] == 1 and d["requester"] == "Budi"
    assert "contact" not in d
    res, d = store.create_request("operating systems three easy pieces", requester="Sari")
    assert res == "duplicate" and d["votes"] == 2
    assert len(store.list_requests()) == 1

def test_existing_catalog_title_rejected():
    res, d = store.create_request("Clean Code", requester="Budi")
    assert res == "in_catalog" and d["biblio_id"] == "B-00402"
    assert store.count() == 0

def test_vote_unknown_id():
    assert store.vote("REQ-9999") is None

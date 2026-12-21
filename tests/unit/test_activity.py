import time
import pytest
from fastapi.testclient import TestClient
from apps.api.main import app
from services.activity import store

U1, U2 = "user-aaaa-0001", "user-bbbb-0002"

@pytest.fixture(autouse=True)
def tmp_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "FILE", tmp_path / "activity.json")

def test_rejects_bad_input():
    assert not store.record("x", "view", "B-00101")
    assert not store.record(U1, "view", "NOPE")
    assert not store.record(U1, "search", query="ab")
    assert not store.record(U1, "delete", "B-00101")

def test_history_is_per_user_unique_and_newest_first():
    for b in ("B-00101", "B-00102", "B-00101"):
        store.record(U1, "view", b)
    store.record(U2, "view", "B-00103")
    store.record(U1, "search", query="Novel  Fantasi")
    h = store.history(U1)
    assert [b["biblio_id"] for b in h["viewed"]] == ["B-00101", "B-00102"]
    assert h["searches"] == ["novel fantasi"]
    assert store.clear_history(U1) == 4 and store.history(U1)["viewed"] == [] and store.history(U2)["viewed"]

def test_trending_uses_activity_then_fills_with_popular():
    assert store.trending(5)["basis"] == "populer"
    for _ in range(3):
        store.record(U1, "view", "B-00104")
    store.record(U2, "view", "B-00105")
    t = store.trending(5)
    assert t["items"][0]["biblio_id"] == "B-00104" and t["basis"] == "aktivitas+populer" and len(t["items"]) == 5

def test_trending_ignores_old_events():
    store.record(U1, "view", "B-00104", now=time.time() - 30 * 86400)
    assert store.trending(3)["basis"] == "populer"

def test_trending_queries_min_users(monkeypatch):
    store.record(U1, "search", query="novel fantasi")
    store.record(U2, "search", query="novel fantasi")
    store.record(U1, "search", query="sejarah perang")
    assert store.trending_queries()[0] == {"query": "novel fantasi", "count": 2}
    monkeypatch.setenv("TRENDING_MIN_USERS", "2")
    assert [q["query"] for q in store.trending_queries()] == ["novel fantasi"]

def test_popular_sorted_and_category_filter():
    p = store.popular(5)
    assert [b["ratings_count"] for b in p] == sorted((b["ratings_count"] for b in p), reverse=True)
    assert all(b["category"] == "Sejarah & Biografi" for b in store.popular(5, "Sejarah & Biografi"))

def test_recommendations_exclude_seen_and_fallback():
    assert store.recommendations(U1)["items"] == []
    store.record(U1, "view", "B-00101")
    r = store.recommendations(U1)
    assert r["basis"] == "riwayat" and r["items"] and all(b["biblio_id"] != "B-00101" for b in r["items"])

def test_api_flow():
    c = TestClient(app)
    assert c.post("/api/v1/activity", json={"user_id": U1, "type": "view", "book_id": "B-00101"}).json() == {"saved": True}
    assert c.post("/api/v1/activity", json={"user_id": "x", "type": "view", "book_id": "B-00101"}).status_code == 422
    c.post("/api/v1/chat", json={"session_id": "act-1", "user_id": U1, "message": "novel fantasi dengan naga"})
    assert c.get(f"/api/v1/users/{U1}/history").json()["searches"]
    assert c.get("/api/v1/trending").json()["items"]
    assert c.get("/api/v1/popular?limit=3").json()["items"][0]["reason"]
    assert c.get(f"/api/v1/users/{U1}/recommendations").json()["items"]
    assert c.get("/api/v1/users/bad/history").status_code == 422
    assert c.delete(f"/api/v1/users/{U1}/history").json()["deleted"] >= 2

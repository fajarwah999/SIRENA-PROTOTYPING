import sys, time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from apps.api.main import app
from services.activity import store

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import seed_demo_activity as seed

c = TestClient(app)

@pytest.fixture(autouse=True)
def tmp_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "FILE", tmp_path / "activity.json")

def test_public_ranking_needs_no_login_and_is_sorted():
    store.record("user-aaaa-0001", "view", "B-00101")
    store.record("user-bbbb-0002", "view", "B-00101")
    store.record("user-bbbb-0002", "shown", "B-00102")
    r = c.get("/api/v1/most-searched")                       # tanpa token
    assert r.status_code == 200
    items = r.json()["items"]
    assert [b["biblio_id"] for b in items[:2]] == ["B-00101", "B-00102"]
    assert items[0]["dilihat"] == 2 and items[0]["total"] == 2 and items[0]["title"] and items[0]["status"]

def test_public_ranking_exposes_no_identity():
    store.record("user-aaaa-0001", "view", "B-00101", name="budi.santoso")
    store.record("user-aaaa-0001", "search", query="novel fantasi", name="budi.santoso")
    txt = c.get("/api/v1/most-searched").text
    assert "budi.santoso" not in txt and "user-aaaa-0001" not in txt and "pengguna" not in txt
    assert c.get("/api/v1/most-searched").json()["queries"] == [{"query": "novel fantasi", "count": 1}]

def test_days_filter_drops_old_events():
    store.record("user-aaaa-0001", "view", "B-00101", now=time.time() - 40 * 86400)
    assert c.get("/api/v1/most-searched?days=30").json()["items"] == []
    assert len(c.get("/api/v1/most-searched").json()["items"]) == 1

def test_seed_fills_ranking_and_clear_keeps_real_activity():
    store.record("user-real-0001", "view", "B-00103")
    n = seed.seed(rng_seed=1)
    assert n == 450
    d = c.get("/api/v1/most-searched?limit=10").json()
    assert len(d["items"]) == 10 and d["queries"] and d["items"][0]["total"] >= d["items"][-1]["total"]
    assert seed.seed(rng_seed=1) == 450 and len(store._load()) == 451      # tidak menggandakan
    removed = seed.clear()
    assert removed == 450 and [e["u"] for e in store._load()] == ["user-real-0001"]

def test_popular_endpoint_public_with_basis():
    r = c.get("/api/v1/popular?limit=5").json()["items"]
    assert len(r) == 5 and r[0]["ratings_count"] >= r[-1]["ratings_count"] and "penilaian" in r[0]["reason"]

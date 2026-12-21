from fastapi.testclient import TestClient
from apps.api.main import app

c = TestClient(app)

def test_chat_keeps_session_and_resets():
    a = c.post("/api/v1/chat", json={"session_id": "api-1", "message": "buku psikologi"}).json()
    b = c.post("/api/v1/chat", json={"session_id": "api-1", "message": "yang pertama masih tersedia?"}).json()
    assert b["books"][0]["biblio_id"] == a["books"][0]["biblio_id"]
    assert c.delete("/api/v1/chat/api-1").json() == {"reset": True}

def test_similar_endpoint_and_stats():
    r = c.get("/api/v1/books/B-02001/similar").json()
    assert r["results"]
    assert c.get("/api/v1/stats").json()["total"] >= 340
    assert c.get("/api/v1/books/NOPE/similar").status_code == 404

def test_health_reports_mode():
    assert c.get("/api/v1/health").json()["mode"] in ("lokal", "llm")

def test_dataset_endpoint_states_source_and_license():
    d = c.get("/api/v1/dataset").json()
    assert d["total"] == d["inti"] + d["kaggle"] == 350 and d["kaggle"] == 284
    assert d["sumber"]["lisensi"] == "CC BY-SA 4.0" and "kaggle.com" in d["sumber"]["kaggle"]
    assert any("Nomor panggil" in x for x in d["simulasi"])

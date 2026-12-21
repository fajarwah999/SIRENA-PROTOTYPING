import json
from services.agent.agent import handle
from services.llm import client

def _mock(monkeypatch, picks_fn):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_API_KEY", "test")
    calls = []
    def fake(url, headers, body, timeout):
        payload = json.loads(body["messages"][0]["content"])
        calls.append(payload)
        text = json.dumps({"answer": "**Ini** pilihan saya.", "picks": picks_fn(payload["kandidat"], len(calls))})
        return {"content": [{"type": "text", "text": text}]}
    monkeypatch.setattr(client, "_post", fake)
    return calls

def pick(c):
    return {k: c[k] for k in ("biblio_id", "title", "call_number")}

def test_llm_picks_pass_verifier(monkeypatch):
    _mock(monkeypatch, lambda cand, n: [pick(cand[0])])
    r = handle("novel fantasi", session_id="l-1")
    assert r["mode"] == "llm" and r["answer"] == "Ini pilihan saya." and len(r["books"]) == 1

def test_llm_hallucination_is_retried_then_clean(monkeypatch):
    fake = {"biblio_id": "B-77777", "title": "Buku Karangan LLM", "call_number": "000 X"}
    calls = _mock(monkeypatch, lambda cand, n: [fake, pick(cand[0])] if n == 1 else [pick(cand[0])])
    r = handle("jaringan komputer", session_id="l-2")
    assert len(calls) == 2 and "catatan_verifikasi" in calls[1]
    assert all(b["biblio_id"] != "B-77777" for b in r["books"]) and r["books"]

def test_llm_persistent_hallucination_falls_back_to_local_text(monkeypatch):
    fake = {"biblio_id": "B-77777", "title": "Buku Karangan LLM", "call_number": "000 X"}
    _mock(monkeypatch, lambda cand, n: [fake])
    r = handle("jaringan komputer", session_id="l-3")
    assert r["blocked"] and r["mode"] == "lokal" and r["books"] and "pilihan saya" not in r["answer"]

def test_llm_failure_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_API_KEY", "test")
    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(client, "_post", boom)
    r = handle("novel fantasi", session_id="l-4")
    assert r["mode"] == "lokal" and r["books"]

def test_prompt_injection_in_message_is_data_only(monkeypatch):
    calls = _mock(monkeypatch, lambda cand, n: [pick(cand[0])])
    handle("cari buku fantasi", session_id="l-5")
    assert "DATA" in client.SYSTEM and "kandidat" in calls[0]

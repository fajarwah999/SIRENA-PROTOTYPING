"""Penyimpanan request buku (JSON file, aman untuk prototipe). Tidak menyentuh katalog (RB-05)."""
import json, threading
from datetime import date
from pathlib import Path

from services.rag.retrieval import BOOKS, tok, _dice

FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "requests.json"
_lock = threading.Lock()
SIMILAR = 0.85  # ambang kemiripan judul (trigram dice)

def _norm(s):
    return " ".join(tok(s))

def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def _save(rows):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

def find_in_catalog(title):
    n = _norm(title)
    for b in BOOKS:
        bn = _norm(b["title"])
        if n and (n == bn or _dice(n, bn) >= SIMILAR):
            return b
    return None

def public(r):
    """Tampilan publik: nama dipersingkat, kontak tidak ditampilkan."""
    return {"id": r["id"], "title": r["title"], "author": r["author"],
            "requester": (r["requester"].split() or ["Anonim"])[0], "reason": r["reason"],
            "votes": r["votes"], "status": r["status"], "created": r["created"]}

def list_requests():
    rows = _load()
    rows.sort(key=lambda r: (-r["votes"], r["created"]), reverse=False)
    return [public(r) for r in rows]

def create_request(title, author="", requester="", contact="", reason=""):
    """Kembalikan (result, data) dengan result: created | duplicate | in_catalog."""
    title, author, requester = title.strip(), author.strip(), requester.strip()
    book = find_in_catalog(title)
    if book:
        return "in_catalog", book
    with _lock:
        rows = _load()
        n = _norm(title)
        for r in rows:
            rn = _norm(r["title"])
            if n == rn or _dice(n, rn) >= SIMILAR:
                r["votes"] += 1
                _save(rows)
                return "duplicate", public(r)
        r = {"id": f"REQ-{len(rows) + 1:04d}", "title": title, "author": author, "requester": requester or "Anonim",
             "contact": contact.strip(), "reason": reason.strip(), "votes": 1, "status": "menunggu",
             "created": date.today().isoformat()}
        rows.append(r)
        _save(rows)
        return "created", public(r)

def vote(req_id):
    with _lock:
        rows = _load()
        for r in rows:
            if r["id"] == req_id:
                r["votes"] += 1
                _save(rows)
                return public(r)
    return None

def count():
    return len(_load())

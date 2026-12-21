"""Memori percakapan per sesi (in-memory, dibatasi). Ganti dengan Redis (REDIS_URL) saat produksi."""
import re, threading
from collections import OrderedDict

MAX_SESSIONS, MAX_TURNS = 500, 12
_S, _lock = OrderedDict(), threading.Lock()
ORD = {"pertama": 0, "satu": 0, "1": 0, "kedua": 1, "dua": 1, "2": 1, "ketiga": 2, "tiga": 2, "3": 2, "terakhir": -1}

def get(session_id):
    sid = session_id or "anon"
    with _lock:
        s = _S.get(sid)
        if s is None:
            s = _S[sid] = {"turns": [], "last_books": [], "last_query": "", "last_intent": "", "seen": set()}
            while len(_S) > MAX_SESSIONS:
                _S.popitem(last=False)
        _S.move_to_end(sid)
        return s

def reset(session_id):
    with _lock:
        return _S.pop(session_id or "anon", None) is not None

def remember(sess, message, out, intent, query=None):
    sess["turns"].append({"role": "user", "text": message})
    sess["turns"].append({"role": "assistant", "text": out["answer"]})
    del sess["turns"][:-MAX_TURNS * 2]
    sess["last_intent"] = intent
    if out["books"]:
        sess["last_books"] = [b["biblio_id"] for b in out["books"]]
        if query is not None:
            if query != sess["last_query"]:
                sess["seen"] = set()
            sess["last_query"] = query
            sess["seen"].update(sess["last_books"])

def ordinal(message):
    """Indeks buku yang dirujuk ('yang kedua', 'nomor 3', 'yang terakhir'), atau None."""
    m = re.search(r"\b(?:yang|nomor|no\.?|buku|ke)\s*(pertama|kedua|ketiga|terakhir|satu|dua|tiga|[123])\b", message.lower())
    if m:
        return ORD[m.group(1)]
    m = re.search(r"\b(pertama|kedua|ketiga|terakhir)\b", message.lower())
    return ORD[m.group(1)] if m else None

"""Riwayat pengguna + sinyal 'sedang dicari' (JSON file, aman untuk prototipe).

Pengguna anonim: browser membuat ID acak (tanpa nama/email). Yang disimpan hanya ID buku yang dilihat
dan KATA KUNCI TOPIK hasil pencarian (bukan kalimat mentah), maksimal 5000 kejadian terakhir.
Env TRENDING_MIN_USERS (default 1): jumlah pengguna berbeda minimum agar sebuah topik tampil di 'sedang dicari'.
"""
import json, os, re, threading, time
from collections import Counter, defaultdict
from pathlib import Path

from services.rag.retrieval import BOOKS, similar_books

FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "activity.json"
MAX_EVENTS, DAY = 5000, 86400
_lock = threading.Lock()
_BY_ID = {b["biblio_id"]: b for b in BOOKS}
USER_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

def valid_user(uid):
    return bool(uid and USER_RE.match(uid))

def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def _save(rows):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(rows[-MAX_EVENTS:], ensure_ascii=False), encoding="utf-8")

def record(user, kind, book_id=None, query=None, now=None, name=None):
    """kind: view | search | shown (buku muncul di jawaban chat). Mengembalikan True bila tersimpan."""
    if not valid_user(user) or kind not in ("view", "search", "shown"):
        return False
    if kind in ("view", "shown") and book_id not in _BY_ID:
        return False
    if kind == "search":
        query = " ".join((query or "").lower().split())[:60]
        if len(query) < 3:
            return False
    ev = {"t": int(now or time.time()), "u": user, "k": kind, "b": book_id if kind != "search" else None,
          "q": query if kind == "search" else None}
    if name:
        ev["n"] = name
    with _lock:
        rows = _load()
        rows.append(ev)
        _save(rows)
    return True

def _uniq(items, n):
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out[:n]

def history(user):
    ev = [e for e in _load() if e["u"] == user][::-1]  # terbaru dulu
    return {"viewed": [_BY_ID[i] for i in _uniq([e["b"] for e in ev if e["k"] == "view"], 12)],
            "searches": _uniq([e["q"] for e in ev if e["k"] == "search"], 10)}

def clear_history(user):
    with _lock:
        rows = _load()
        keep = [e for e in rows if e["u"] != user]
        _save(keep)
    return len(rows) - len(keep)

def popular(limit=8, category=None):
    """Populer menurut jumlah penilaian pembaca di dataset (hanya buku yang punya data rating)."""
    items = [b for b in BOOKS if b.get("ratings_count") and (not category or b["category"] == category)]
    items.sort(key=lambda b: -b["ratings_count"])
    return [dict(b, reason=f"Rating {str(b['rating']).replace('.', ',')} · {format(b['ratings_count'], ',').replace(',', '.')} penilaian") for b in items[:limit]]

def trending(limit=8, days=7, now=None):
    """Buku paling sering dilihat/ditampilkan beberapa hari terakhir; sisanya diisi buku populer."""
    cut = (now or time.time()) - days * DAY
    score, views = Counter(), Counter()
    for e in _load():
        if e["t"] < cut or not e["b"]:
            continue
        score[e["b"]] += 3 if e["k"] == "view" else 1
        views[e["b"]] += e["k"] == "view"
    items = [dict(_BY_ID[i], reason=f"dilihat {views[i]}x · {days} hari terakhir" if views[i] else f"muncul di chat · {days} hari terakhir")
             for i, _ in score.most_common(limit)]
    basis = "aktivitas"
    if len(items) < limit:
        have = {b["biblio_id"] for b in items}
        items += [b for b in popular(limit * 2) if b["biblio_id"] not in have][:limit - len(items)]
        basis = "aktivitas+populer" if score else "populer"
    return {"items": items, "basis": basis}

def trending_queries(limit=6, days=7, now=None):
    cut = (now or time.time()) - days * DAY
    users, count = defaultdict(set), Counter()
    for e in _load():
        if e["k"] == "search" and e["t"] >= cut:
            users[e["q"]].add(e["u"])
            count[e["q"]] += 1
    need = int(os.getenv("TRENDING_MIN_USERS", "1"))
    return [{"query": q, "count": c} for q, c in count.most_common() if len(users[q]) >= need][:limit]

def recommendations(user, limit=8):
    """Rekomendasi pribadi dari buku yang dilihat (lebih baru = bobot lebih besar) + topik pencarian."""
    from services.rag.retrieval import search_books
    h = history(user)
    seeds = list(h["viewed"][:5])
    for q in h["searches"][:2]:
        r, _ = search_books(q, 1)
        seeds += r
    if not seeds:
        return {"items": [], "basis": "belum ada riwayat"}
    seen = {b["biblio_id"] for b in h["viewed"]}
    score, why = Counter(), {}
    for rank, s in enumerate(seeds):
        for pos, b in enumerate(similar_books(s["biblio_id"], 6)):
            if b["biblio_id"] in seen:
                continue
            score[b["biblio_id"]] += (6 - pos) / (1 + 0.3 * rank)
            why.setdefault(b["biblio_id"], s["title"].split(":")[0])
    top = [i for i, _ in score.most_common(limit)]
    return {"items": [dict(_BY_ID[i], reason=f"mirip \"{why[i][:30]}\"") for i in top], "basis": "riwayat"}


# ---------------------------------------------------------------- analitik (admin) & riwayat akun
def _who(e):
    return e.get("n") or "anon-" + e["u"][:6]

def top_books(limit=20, days=None, now=None):
    """Peringkat buku paling dicari: dilihat (detail dibuka) + muncul di hasil pencarian chat."""
    cut = (now or time.time()) - days * DAY if days else 0
    views, shown, who = Counter(), Counter(), defaultdict(set)
    for e in _load():
        if e["t"] < cut or not e["b"]:
            continue
        (views if e["k"] == "view" else shown)[e["b"]] += 1
        who[e["b"]].add(e.get("n") or e["u"])
    rows = [{"biblio_id": i, "title": _BY_ID[i]["title"], "author": _BY_ID[i]["author"], "category": _BY_ID[i]["category"],
             "dilihat": views[i], "muncul": shown[i], "total": views[i] + shown[i], "pengguna": len(who[i])}
            for i in set(views) | set(shown)]
    rows.sort(key=lambda r: (-r["total"], -r["dilihat"], r["title"]))
    return rows[:limit]

def top_queries(limit=20, days=None, now=None):
    cut = (now or time.time()) - days * DAY if days else 0
    count, who = Counter(), defaultdict(set)
    for e in _load():
        if e["k"] == "search" and e["t"] >= cut:
            count[e["q"]] += 1
            who[e["q"]].add(e.get("n") or e["u"])
    return [{"query": q, "count": c, "pengguna": len(who[q])} for q, c in count.most_common(limit)]

def search_log(limit=100, now=None):
    """Riwayat pencarian terbaru semua pengguna (untuk admin)."""
    ev = [e for e in _load() if e["k"] == "search"][::-1][:limit]
    return [{"t": e["t"], "pengguna": _who(e), "query": e["q"]} for e in ev]

def history_by_name(name):
    """Riwayat milik akun (diikat ke username, bukan ke ID browser)."""
    ev = [e for e in _load() if e.get("n") == name][::-1]
    return {"viewed": [_BY_ID[i] for i in _uniq([e["b"] for e in ev if e["k"] == "view"], 12)],
            "searches": _uniq([e["q"] for e in ev if e["k"] == "search"], 10)}


def most_searched(limit=15, days=None, now=None):
    """Peringkat PUBLIK buku paling dicari (agregat saja: tanpa nama atau ID pengguna)."""
    return [dict(_BY_ID[r["biblio_id"]], dilihat=r["dilihat"], muncul=r["muncul"], total=r["total"])
            for r in top_books(limit, days, now)]

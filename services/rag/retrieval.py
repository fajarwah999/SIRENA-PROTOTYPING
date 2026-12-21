"""Retrieval SIRENA: BM25 berbobot per-field + sinonim ID/EN + toleransi salah ketik (trigram).

Tanpa dependensi eksternal. Pada tahap lanjut, skor ini bisa digabung dengan vektor embedding
(pgvector, lihat docker-compose) tanpa mengubah antarmuka `search_books`.
"""
import json, math, re
from collections import Counter, defaultdict
from pathlib import Path

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
BOOKS = json.loads((RAW / "books.json").read_text(encoding="utf-8"))
FAQ = json.loads((RAW / "faq.json").read_text(encoding="utf-8"))
_LEX = json.loads((RAW / "lexicon.json").read_text(encoding="utf-8"))

# kata kendali (bukan topik): mengatur urutan/filter, bukan bahan pencarian
CONTROL = {"populer", "terpopuler", "terlaris", "favorit", "terbaik", "terbaru", "baru", "tersedia", "ready",
           "lain", "lainnya", "mirip", "serupa", "sejenis", "seperti", "kayak", "yang", "dong", "deh", "sih",
           "kak", "min", "bagus", "menarik", "seru", "rating", "tinggi", "paling", "sekitar", "soal", "mengenai"}
STOP = set(_LEX["stop"]) | CONTROL
SYN = _LEX["syn"]
FIELD_W = {"title": 3.0, "author": 2.0, "subject": 2.0, "category": 1.5, "abstract": 1.0}
K1, B = 1.4, 0.75

def tok(s):
    return re.sub(r"[^a-z0-9\s]", " ", s.lower()).split()

def _tri(w):
    s = f" {w} "
    return {s[i:i + 3] for i in range(len(s) - 2)}

def _dice(a, b):
    A, B_ = _tri(a), _tri(b)
    return 2 * len(A & B_) / (len(A) + len(B_))

# ---------------------------------------------------------------- indeks
def _theme_text(b):
    """Abstrak tanpa kalimat rating (angka tidak berguna untuk pencarian)."""
    return b["abstract"].split("Rating pembaca")[0]

_TF, _LEN, _DF = [], [], Counter()
for _b in BOOKS:
    tf = Counter()
    for f, w in FIELD_W.items():
        text = _theme_text(_b) if f == "abstract" else _b.get(f, "")
        for t in tok(text):
            tf[t] += w
    _TF.append(tf)
    _LEN.append(sum(tf.values()))
    _DF.update(tf.keys())
_N = len(BOOKS)
_AVG = sum(_LEN) / max(_N, 1)
_IDF = {t: math.log(1 + (_N - n + 0.5) / (n + 0.5)) for t, n in _DF.items()}
_VOCAB_TRI = {t: _tri(t) for t in _DF if len(t) > 3}
_IDX = {b["biblio_id"]: i for i, b in enumerate(BOOKS)}

def _fuzzy(term, floor=0.6, k=2):
    """Kata di kosakata indeks yang mirip dengan `term` (salah ketik)."""
    if len(term) <= 3 or term in _DF:
        return []
    A = _tri(term)
    sc = [(2 * len(A & T) / (len(A) + len(T)), v) for v, T in _VOCAB_TRI.items()]
    return [(v, s) for s, v in sorted(sc, reverse=True)[:k] if s >= floor]

def _bm25(i, term):
    f = _TF[i].get(term, 0)
    if not f:
        return 0.0
    return _IDF[term] * f * (K1 + 1) / (f + K1 * (1 - B + B * _LEN[i] / _AVG))

# ---------------------------------------------------------------- pemahaman kueri
def parse_query(query):
    """Ekstrak sinyal non-topik dari kalimat: urutan, ketersediaan."""
    t = query.lower()
    return {
        "popular": bool(re.search(r"populer|terlaris|favorit|terbaik|rating tinggi|paling bagus", t)),
        "newest": bool(re.search(r"terbaru|paling baru|rilis baru", t)),
        "only_available": bool(re.search(r"yang tersedia|\bready\b|bisa (langsung )?dipinjam|masih ada", t)),
    }

def _terms(query):
    base = [w for w in tok(query) if w not in STOP]
    toks, terms, seen = tok(query), [], set()
    def add(w, wt):
        if w not in seen:
            seen.add(w)
            terms.append((w, wt))
    for w in base:
        add(w, 1.0)
    for w in base:
        for x in SYN.get(w, []):
            for part in tok(x):  # sinonim bisa berupa frasa
                add(part, 0.6)
    for a, b2 in zip(toks, toks[1:]):  # bigram, mis. "fiksi ilmiah"
        for x in SYN.get(f"{a} {b2}", []):
            add(x, 0.8)
    return base, terms

def search_books_scored(query, limit=3, exclude=()):
    """Kembalikan (daftar {book, score, matched}, kata_dasar, cakupan_kueri)."""
    base, terms = _terms(query)
    expanded = []
    for w, wt in terms:
        if w in _DF:
            expanded.append((w, wt, w))
        else:
            expanded += [(v, wt * s * 0.85, w) for v, s in _fuzzy(w)]
    ranked = []
    for i, b in enumerate(BOOKS):
        if b["biblio_id"] in exclude:
            continue
        score, hit = 0.0, set()
        for w, wt, origin in expanded:
            s = _bm25(i, w)
            if s:
                score += wt * s
                hit.add(origin)
        if score:
            ranked.append((score, i, hit))
    if not ranked:
        return [], base, 0.0
    ranked.sort(key=lambda x: (-x[0], x[1]))
    top = ranked[0][0]
    keep = [r for r in ranked if r[0] >= max(1.0, 0.35 * top)][:limit]
    if not keep:
        return [], base, 0.0
    bset = set(base)
    cover = len(keep[0][2] & bset) / len(bset) if bset else 0.0
    out = [{"book": BOOKS[i], "score": round(s, 2), "matched": sorted(h & bset or h)} for s, i, h in keep]
    return out, base, cover

def search_books(query, limit=3):
    """Antarmuka lama: (daftar_buku, kata_dasar)."""
    res, base, _ = search_books_scored(query, limit)
    return [r["book"] for r in res], base

def rank_by(books, key):
    """Urutkan hasil berdasarkan 'popular' (jumlah penilaian) atau 'newest' (tahun terbit)."""
    if key == "popular":
        return sorted(books, key=lambda b: -(b.get("ratings_count") or 0))
    if key == "newest":
        return sorted(books, key=lambda b: -(b.get("year") or 0))
    return books

# ---------------------------------------------------------------- kemiripan & judul
def _vec(i):
    b = BOOKS[i]
    v = defaultdict(float)
    for f, w in (("subject", 2.0), ("category", 1.0), ("title", 1.0), ("abstract", 0.7)):
        text = _theme_text(b) if f == "abstract" else b.get(f, "")
        for t in tok(text):
            v[t] += w * _IDF.get(t, 0)
    return v

_VEC = [_vec(i) for i in range(_N)]
_NORM = [math.sqrt(sum(x * x for x in v.values())) or 1.0 for v in _VEC]

def similar_books(biblio_id, limit=3, exclude=()):
    """Buku paling mirip secara topik (cosine TF-IDF atas subjek, kategori, judul, abstrak)."""
    i = _IDX.get(biblio_id)
    if i is None:
        return []
    a, out = _VEC[i], []
    for j, v in enumerate(_VEC):
        if j == i or BOOKS[j]["biblio_id"] in exclude:
            continue
        dot = sum(x * v.get(t, 0) for t, x in a.items())
        if dot:
            out.append((dot / (_NORM[i] * _NORM[j]), j))
    out.sort(key=lambda x: (-x[0], x[1]))
    return [BOOKS[j] for s, j in out[:limit] if s >= 0.12]

def find_title(query):
    """Cari buku yang judulnya disebut langsung dalam kalimat (judul utama sebelum ':')."""
    q = f" {' '.join(tok(query))} "
    best, bl = None, 0
    for b in BOOKS:
        nt = " ".join(tok(b["title"].split(":")[0]))
        if len(nt) >= 4 and f" {nt} " in q and len(nt) > bl:
            best, bl = b, len(nt)
    return best

def search_faq(query):
    q, best, bs = set(tok(query)), None, 0
    for f in FAQ:
        s = len(q & set(tok(f["kw"])))
        if s > bs:
            best, bs = f, s
    return best

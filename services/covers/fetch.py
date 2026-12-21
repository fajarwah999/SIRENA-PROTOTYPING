"""Ambil foto sampul asli dari Open Library (butuh internet). Hanya pustaka standar Python.

Urutan: 1) lewat ISBN, 2) cari lewat judul + penulis. Dipakai oleh API (unduh otomatis saat buku pertama ditampilkan)
dan oleh scripts/download_covers.py. Matikan unduh otomatis dengan env COVERS_ONLINE=0.
"""
import json, os, time, urllib.parse, urllib.request

UA = {"User-Agent": "SIRENA-prototype/0.7 (tugas kuliah)"}
MIN_BYTES = 2000  # placeholder/gambar kosong Open Library jauh lebih kecil
TIMEOUT = 5


def fetch(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def is_jpeg(data):
    return len(data) >= MIN_BYTES and data[:3] == b"\xff\xd8\xff"


def by_isbn(isbn):
    try:
        data = fetch(f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false")
        return data if is_jpeg(data) else None
    except Exception:
        return None


def by_title(title, author):
    try:
        q = urllib.parse.urlencode({"title": title, "author": author, "limit": 1, "fields": "cover_i"})
        docs = json.loads(fetch("https://openlibrary.org/search.json?" + q)).get("docs") or []
        if not docs or not docs[0].get("cover_i"):
            return None
        data = fetch(f"https://covers.openlibrary.org/b/id/{docs[0]['cover_i']}-L.jpg?default=false")
        return data if is_jpeg(data) else None
    except Exception:
        return None


def get_real_cover(b):
    """Kembalikan byte JPEG sampul asli buku b, atau None bila tidak ketemu / offline."""
    isbn = "".join(c for c in str(b.get("isbn13") or "") if c.isdigit())
    data = by_isbn(isbn) if isbn else None
    return data or by_title(b.get("title", ""), (b.get("author") or "").split(",")[0])


# ---- penjaga agar tidak memperlambat halaman saat offline / buku memang tidak punya sampul
_MISS, MISS_TTL = {}, 1800        # buku yang gagal dicoba lagi setelah 30 menit
_fail_streak, _paused_until = 0, 0.0


def enabled():
    return os.getenv("COVERS_ONLINE", "1") != "0"


def try_fetch(b, now=None):
    """Unduh dengan pembatasan. None bila dilewati atau gagal."""
    global _fail_streak, _paused_until
    now = now or time.time()
    if not enabled() or now < _paused_until or now - _MISS.get(b["biblio_id"], -MISS_TTL) < MISS_TTL:
        return None
    data = get_real_cover(b)
    if data:
        _fail_streak = 0
        return data
    _MISS[b["biblio_id"]] = now
    _fail_streak += 1
    if _fail_streak >= 6:         # kemungkinan besar offline: berhenti mencoba 5 menit
        _paused_until, _fail_streak = now + 300, 0
    return None

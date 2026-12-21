"""Tool Layer read-only ke katalog (RB-05). Tidak ada fungsi tulis."""
from collections import Counter

from services.rag.retrieval import BOOKS, find_title, search_books, similar_books, tok  # noqa: F401

CATALOG = {b["biblio_id"]: b for b in BOOKS}

def get_book(biblio_id):
    return CATALOG.get(biblio_id)

def check_availability(biblio_id):
    b = CATALOG.get(biblio_id)
    return None if not b else {"biblio_id": biblio_id, "status": b["status"], "location": b["location"]}

def list_books(category=None, status=None, q=None, sort=None, page=1, per_page=12):
    """Telusuri katalog dengan filter (read-only) dan paginasi."""
    items = list(BOOKS)
    if category:
        items = [b for b in items if b.get("category") == category]
    if status:
        items = [b for b in items if b["status"] == status]
    if q:
        words = tok(q)
        def hay(b):
            return " ".join(tok(" ".join([b["title"], b["author"], b["subject"], b["call_number"]])))
        items = [b for b in items if all(w in hay(b) for w in words)]
    if sort == "terbaru":
        items.reverse()
    elif sort == "populer":
        items.sort(key=lambda b: -(b.get("ratings_count") or 0))
    elif sort == "rating":
        items.sort(key=lambda b: -(b.get("rating") or 0))
    elif sort == "tahun":
        items.sort(key=lambda b: -(b.get("year") or 0))
    page, per_page = max(page, 1), min(max(per_page, 1), 50)
    start = (page - 1) * per_page
    return {"total": len(items), "page": page, "per_page": per_page, "items": items[start:start + per_page]}

def categories():
    c = Counter(b.get("category", "Lainnya") for b in BOOKS)
    return [{"name": k, "count": v} for k, v in c.items()]

def stats():
    total = len(BOOKS)
    avail = sum(b["status"] == "tersedia" for b in BOOKS)
    return {"total": total, "tersedia": avail, "dipinjam": total - avail, "kategori": len(categories())}


def dataset_info():
    """Asal-usul data katalog, untuk ditampilkan di UI dan API (lihat docs/DATASET.md)."""
    kg = [b for b in BOOKS if b.get("source") == "goodbooks-10k"]
    return {
        "total": len(BOOKS), "inti": len(BOOKS) - len(kg), "kaggle": len(kg),
        "kategori": len({b["category"] for b in BOOKS}),
        "sumber": {
            "nama": "goodbooks-10k", "pembuat": "Zygmunt Zajac", "tahun": 2017,
            "asal": "Metadata buku diekstrak dari Goodreads oleh pembuat dataset.",
            "kaggle": "https://www.kaggle.com/datasets/zygmunt/goodbooks-10k",
            "github": "https://github.com/zygmuntz/goodbooks-10k",
            "lisensi": "CC BY-SA 4.0", "lisensi_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "sitasi": "Z. Zajac, Goodbooks-10k: a new dataset for book recommendations, FastML, 2017.",
        },
        "inti_catatan": "66 judul inti informatika adalah katalog contoh bawaan proyek, bukan dari Kaggle.",
        "asli": ["Judul, penulis, tahun terbit", "Rating rata-rata dan jumlah penilaian", "ISBN dan ID Goodreads", "Tag topik (subjek)"],
        "turunan": ["Kategori (pemetaan dari tag oleh tim)"],
        "simulasi": ["Abstrak (disusun otomatis, bukan sinopsis asli)", "Nomor panggil dan rak", "Status tersedia/dipinjam"],
        "filter": ["Bahasa Inggris, rating minimal 3,8, tahun terbit tersedia", "Satu buku per seri, maksimal dua per penulis",
                   "Urut jumlah penilaian terbanyak dengan kuota per kategori"],
        "dokumen": "docs/DATASET.md",
    }

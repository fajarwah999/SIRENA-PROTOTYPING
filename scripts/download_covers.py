"""Unduh foto sampul asli semua buku dari Open Library ke data/covers/<biblio_id>.jpg.

Jalankan sekali dari folder utama proyek (butuh internet):
    python scripts/download_covers.py            # hanya yang belum ada
    python scripts/download_covers.py --force    # unduh ulang semuanya

Catatan: aplikasi juga mengunduh sampul otomatis saat buku pertama ditampilkan; skrip ini untuk mengunduh semuanya sekaligus.
Yang tidak ketemu dilewati (tetap pakai sampul buatan).
Hanya pustaka standar Python. Gambar adalah milik pemegang hak cipta masing-masing; cukup untuk prototipe/tugas.
"""
import argparse, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOKS = ROOT / "data" / "raw" / "books.json"
OUT = ROOT / "data" / "covers"
sys.path.insert(0, str(ROOT))
from services.covers import fetch as F  # noqa: E402


def work(b, force):
    dest = OUT / f"{b['biblio_id']}.jpg"
    if dest.exists() and not force:
        return b["biblio_id"], "sudah ada"
    data = F.get_real_cover(b)
    time.sleep(0.2)
    if not data:
        return b["biblio_id"], "tidak ketemu"
    dest.write_bytes(data)
    return b["biblio_id"], "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    books = json.loads(BOOKS.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    stats = {"ok": 0, "sudah ada": 0, "tidak ketemu": 0}
    with ThreadPoolExecutor(a.workers) as ex:
        for i, (bid, st) in enumerate(ex.map(lambda b: work(b, a.force), books), 1):
            stats[st] += 1
            if i % 25 == 0 or i == len(books):
                print(f"{i}/{len(books)}  baru: {stats['ok']}  sudah ada: {stats['sudah ada']}  tidak ketemu: {stats['tidak ketemu']}", flush=True)
    if stats["ok"] + stats["sudah ada"] == 0:
        print("Tidak ada gambar yang terunduh. Cek koneksi internet / firewall ke covers.openlibrary.org.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

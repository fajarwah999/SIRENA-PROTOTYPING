"""Isi aktivitas CONTOH agar peringkat 'paling dicari' dan Dashboard admin terlihat saat demo.

Data ini BUATAN (pengguna demo-user-01..12), bukan aktivitas nyata. Hapus kapan saja dengan --clear.
Pakai:
  python scripts/seed_demo_activity.py            # isi data contoh (14 hari terakhir)
  python scripts/seed_demo_activity.py --clear    # hapus hanya data contoh, aktivitas asli tetap
"""
import argparse, random, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.activity import store
from services.rag.retrieval import BOOKS

PREFIX = "demo-user-"
QUERIES = [("novel fantasi", 9), ("machine learning", 8), ("sejarah perang", 7), ("jaringan komputer", 7), ("psikologi kebiasaan", 6),
           ("pemrograman python", 6), ("bisnis startup", 5), ("filsafat", 4), ("keamanan siber", 4), ("misteri detektif", 3),
           ("matematika", 3), ("kepemimpinan", 3)]

def clear():
    rows = store._load()
    keep = [e for e in rows if not e["u"].startswith(PREFIX)]
    store._save(keep)
    return len(rows) - len(keep)

def seed(now=None, days=14, events=450, rng_seed=7):
    clear()  # jangan menggandakan data contoh
    now, rng = int(now or time.time()), random.Random(rng_seed)
    ranked = sorted([b for b in BOOKS if b.get("ratings_count")], key=lambda b: -b["ratings_count"])[:25]
    core = [b for b in BOOKS if not b.get("ratings_count")]
    pool = ranked + rng.sample(core, 12)
    weights = [1 / (i + 1) ** 0.9 for i in range(len(pool))]
    users = [f"{PREFIX}{i:02d}" for i in range(1, 13)]
    out = []
    for _ in range(events):
        u = rng.choice(users)
        age = int((rng.random() ** 1.6) * days * 86400)  # lebih banyak aktivitas yang baru
        ev = {"t": now - age, "u": u, "k": None, "b": None, "q": None}
        if int(u[-2:]) % 2 == 0:
            ev["n"] = "demo.user" + u[-2:]
        r = rng.random()
        if r < 0.20:
            ev.update(k="search", q=rng.choices([q for q, _ in QUERIES], [w for _, w in QUERIES])[0])
        else:
            ev.update(k="view" if r < 0.70 else "shown", b=rng.choices(pool, weights)[0]["biblio_id"])
        out.append(ev)
    out.sort(key=lambda e: e["t"])
    store._save(store._load() + out)
    return len(out)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clear", action="store_true", help="hapus data contoh")
    a = ap.parse_args()
    print(f"Dihapus {clear()} kejadian contoh" if a.clear else f"Ditambahkan {seed()} kejadian contoh (pengguna demo-user-01..12)")

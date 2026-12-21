"""Bangun katalog SIRENA = 66 buku inti (books_core.json) + ~284 buku dari goodbooks-10k.

Sumber: dataset goodbooks-10k oleh Zygmunt Zajac (2017), lisensi CC BY-SA 4.0.
Kaggle: https://www.kaggle.com/datasets/zygmunt/goodbooks-10k  |  GitHub: https://github.com/zygmuntz/goodbooks-10k
Lihat docs/DATASET.md untuk asal-usul, filter, dan batasan data.
Butuh 3 file CSV: books.csv, tags.csv, book_tags.csv.

Pakai:
  python scripts/build_dataset.py --src path/ke/folder/csv     # CSV hasil unduhan Kaggle
  python scripts/build_dataset.py --download                   # unduh dari mirror GitHub
Hasil: data/raw/books.json. Deterministik (seed tetap), jadi bisa diulang.
Catatan: nomor panggil, rak, dan status pinjam dibuat fiktif; abstrak disusun dari tag/metadata.
"""
import argparse, json, random, re, urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MIRROR = "https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/"

# kategori -> (kuota, tag penentu, kode DDC fiktif, rak)
CATS = {
    "Sastra Klasik":                (45, ["classics"], "823", "Rak 10-A"),
    "Fantasi & Fiksi Ilmiah":       (55, ["fantasy", "science-fiction", "dystopia"], "813", "Rak 10-B"),
    "Misteri & Thriller":           (40, ["mystery", "thriller", "crime"], "813", "Rak 10-C"),
    "Fiksi Populer & Remaja":       (45, ["young-adult", "romance", "historical-fiction", "horror", "contemporary"], "813", "Rak 11-A"),
    "Sejarah & Biografi":           (30, ["history", "biography", "memoir", "autobiography"], "909", "Rak 12-A"),
    "Sains Populer":                (22, ["science", "nature", "technology", "mathematics"], "500", "Rak 12-B"),
    "Psikologi & Pengembangan Diri": (22, ["psychology", "self-help", "personal-development"], "150", "Rak 12-C"),
    "Filsafat & Sosial":            (15, ["philosophy", "politics", "sociology", "religion"], "100", "Rak 13-A"),
    "Manajemen & Bisnis":           (10, ["business", "economics", "leadership"], "658", "Rak 8-B"),
}
ALIAS = {"classic", "sci-fi", "ya", "dystopian", "fantasy-fiction", "nonfiction", "non-fiction", "fiction", "scifi", "science-fiction-fantasy"}
NONFIC = {"Sejarah & Biografi", "Sains Populer", "Psikologi & Pengembangan Diri", "Filsafat & Sosial", "Manajemen & Bisnis"}
NOISE = re.compile(r"(?:read|own|favou?rite|wish|shelf|library|kindle|ebook|audio|default|book|^[0-9-]+$|owned|series|mine|buy|borrow|collection|bought|school|classroom|gift|re-?read|abandon|dnf)", re.I)
ID_TAG = {  # tag Inggris -> frasa Indonesia untuk abstrak
    "fantasy": "fantasi", "science-fiction": "fiksi ilmiah", "dystopia": "distopia", "classics": "sastra klasik",
    "mystery": "misteri", "thriller": "thriller", "crime": "kriminal", "young-adult": "remaja", "romance": "romansa",
    "historical-fiction": "fiksi sejarah", "horror": "horor", "contemporary": "kontemporer", "history": "sejarah",
    "biography": "biografi", "memoir": "memoar", "non-fiction": "nonfiksi", "science": "sains", "psychology": "psikologi",
    "self-help": "pengembangan diri", "philosophy": "filsafat", "politics": "politik", "sociology": "sosiologi",
    "religion": "agama", "business": "bisnis", "economics": "ekonomi", "leadership": "kepemimpinan", "adventure": "petualangan",
    "war": "perang", "magic": "sihir", "fiction": "fiksi", "literature": "sastra", "humor": "humor", "novels": "novel",
    "adult": "dewasa", "paranormal": "paranormal", "nature": "alam", "mathematics": "matematika", "technology": "teknologi",
    "autobiography": "autobiografi", "feminism": "feminisme", "education": "pendidikan", "spirituality": "spiritualitas",
    "britain": "Inggris", "american": "Amerika", "russian-literature": "sastra Rusia", "french-literature": "sastra Prancis",
    "time-travel": "perjalanan waktu", "dragons": "naga", "vampires": "vampir", "detective": "detektif", "psychological-thriller": "thriller psikologis",
    "space": "luar angkasa", "world-war-ii": "Perang Dunia II", "ancient-history": "sejarah kuno", "essays": "esai",
}

def get(src, name, download):
    p = Path(src) / name
    if p.exists():
        return pd.read_csv(p)
    if not download:
        raise SystemExit(f"{p} tidak ada. Pakai --src folder CSV Kaggle atau --download.")
    Path(src).mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(MIRROR + name, p)
    return pd.read_csv(p)

def clean_title(t):
    t = re.sub(r"\s*\([^)]*#\d+[^)]*\)\s*$", "", t)
    return re.sub(r"\s*\([^)]*(?:Readers|Level \d)[^)]*\)\s*$", "", t).strip()

def series_key(t):
    m = re.search(r"\(([^)]*?)(?:,\s*)?#(\d+)\)\s*$", t)
    return m.group(1).strip().lower() if m else None

def call_number(ddc, author, title, used):
    last = re.sub(r"[^A-Za-z]", "", author.split(",")[0].split()[-1] if author.split() else "ANON").upper()[:3].ljust(3, "X")
    words = [w for w in re.findall(r"[A-Za-z]+", title) if w.lower() not in ("the", "a", "an")]
    cn, k = f"{ddc} {last} {(words[0][0] if words else 'x').lower()}", 1
    while cn in used:
        k += 1
        cn = f"{ddc} {last} {(words[0][0] if words else 'x').lower()}{k}"
    used.add(cn)
    return cn

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "data" / "external" / "goodbooks"))
    ap.add_argument("--download", action="store_true")
    a = ap.parse_args()
    books, tags, bt = (get(a.src, n, a.download) for n in ("books.csv", "tags.csv", "book_tags.csv"))
    core = json.loads((RAW / "books_core.json").read_text(encoding="utf-8"))
    core_titles = {re.sub(r"\W+", " ", b["title"].lower()).strip() for b in core}

    tg = bt.merge(tags, on="tag_id")
    tg["tag_name"] = tg["tag_name"].astype(str)
    tg = tg[~tg["tag_name"].str.contains(NOISE)]
    top = {k: g.sort_values("count", ascending=False) for k, g in tg.groupby("goodreads_book_id")}

    books = books[books["language_code"].astype(str).str.startswith("en")]
    books = books[(books["average_rating"] >= 3.8) & books["original_publication_year"].notna()]
    books = books.sort_values("ratings_count", ascending=False)

    cand = {c: [] for c in CATS}
    for _, r in books.iterrows():
        t = top.get(r["goodreads_book_id"])
        if t is None:
            continue
        w = t.set_index("tag_name")["count"].head(40)
        nonfic = w.get("non-fiction", 0) > w.get("fiction", 0) * 0.5
        best, bs = None, 0
        for c, (_, keys, _, _) in CATS.items():
            if (c in NONFIC) != bool(nonfic):
                continue
            s = sum(w.get(k, 0) for k in keys)
            if s > bs:
                best, bs = c, s
        if best and bs > 0:
            cand[best].append((r, list(w.index[:12])))

    rng, used, out, per_author, seen_series = random.Random(2026), set(b["call_number"] for b in core), [], {}, set()
    n = 2000
    for c, (quota, _, ddc, shelf) in CATS.items():
        got = 0
        for r, wtags in cand[c]:
            if got >= quota:
                break
            title = clean_title(r["title"])
            authors = ", ".join(re.sub(r"\s+", " ", x).strip() for x in r["authors"].split(",")[:2])
            norm = re.sub(r"\W+", " ", title.lower()).strip()
            sk, au = series_key(r["title"]), r["authors"].split(",")[0].strip()
            if norm in core_titles or (sk and sk in seen_series) or per_author.get(au, 0) >= 2:
                continue
            core_titles.add(norm)
            if sk:
                seen_series.add(sk)
            per_author[au] = per_author.get(au, 0) + 1
            subj_tags = [x for x in wtags if x.isascii() and x not in ALIAS][:5]
            subject = ", ".join(subj_tags) or c.lower()
            idn = [ID_TAG[x] for x in subj_tags if x in ID_TAG][:4]
            year, rating = int(r["original_publication_year"]), float(r["average_rating"])
            abstract = (f"{'Buku nonfiksi' if c in NONFIC else 'Novel'} karya {authors}, pertama terbit {year}. "
                        f"{'Tema: ' + ', '.join(idn) + '. ' if idn else ''}"
                        f"Rating pembaca {str(rating).replace('.', ',')}/5 dari {format(int(r['ratings_count']), ',').replace(',', '.')} penilaian.")
            n += 1
            isbn = r["isbn13"]
            out.append({
                "biblio_id": f"B-{n:05d}", "title": title, "author": authors, "subject": subject, "abstract": abstract,
                "call_number": call_number(ddc, authors, title, used), "location": shelf,
                "status": "dipinjam" if rng.random() < 0.25 else "tersedia", "category": c,
                "year": year, "rating": round(rating, 2), "ratings_count": int(r["ratings_count"]),
                "isbn13": str(int(isbn)) if pd.notna(isbn) else "", "source": "goodbooks-10k",
                "goodbooks_book_id": int(r["book_id"]), "goodreads_book_id": int(r["goodreads_book_id"]),
                "source_url": f"https://www.goodreads.com/book/show/{int(r['goodreads_book_id'])}",
            })
            got += 1
        print(f"{c}: {got}/{quota} (kandidat {len(cand[c])})")
    (RAW / "books.json").write_text(json.dumps(core + out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Total katalog:", len(core) + len(out))

if __name__ == "__main__":
    main()

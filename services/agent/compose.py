"""Penyusun jawaban lokal: kalimat alami berbasis fakta katalog (tanpa LLM, tanpa halusinasi)."""

def _pick(options, seed):
    return options[sum(map(ord, seed)) % len(options)]

def first_author(b):
    a = [x.strip() for x in b["author"].split(",") if x.strip()]
    return (a[0] + (" dkk." if len(a) > 2 else "")) if a else "penulis tidak diketahui"

def short(b, n=46):
    t = b["title"].split(":")[0]
    return t if len(t) <= n else t[:n - 1] + "…"

def where(b):
    return f"tersedia di {b['location']}" if b["status"] == "tersedia" else "sedang dipinjam"

def _topics(b):
    return [t.strip() for t in b.get("subject", "").split(",") if t.strip()]

def shared_topics(a, b):
    return [t for t in _topics(a) if t in set(_topics(b))][:3]

def smalltalk(msg):
    m = msg.lower()
    if any(k in m for k in ("terima", "makasih", "thank", "mantap", "sip")):
        return _pick(["Sama-sama! Kalau mau cari buku lain, tinggal tanya.", "Senang bisa membantu. Ada topik lain yang ingin dicari?"], m)
    if any(k in m for k in ("siapa", "bisa apa", "fitur", "bantuan", "help", "cara pakai")):
        return ("Saya SIRENA, asisten referensi perpustakaan. Saya bisa mencarikan buku berdasarkan topik, judul, atau penulis, "
                "mengecek ketersediaan dan lokasi rak, mencari buku yang mirip, serta menjawab aturan layanan. "
                "Saya hanya membaca katalog, jadi peminjaman tetap di meja layanan.")
    return _pick(["Halo! Mau cari buku tentang apa hari ini?", "Hai! Sebutkan topik, judul, atau penulis, nanti saya carikan di katalog."], m)

def search(query, base, results, cover, flags, hidden_borrowed=0):
    n, top = len(results), results[0]
    topic = " ".join(base) or query
    s = [f"Untuk \"{topic}\" ada {n} buku di katalog yang cocok." if n > 1 else f"Untuk \"{topic}\" ada 1 buku yang cocok."]
    if flags.get("popular"):
        s.append("Saya urutkan dari yang paling banyak dinilai pembaca.")
    elif flags.get("newest"):
        s.append("Saya urutkan dari tahun terbit terbaru.")
    s.append(f"Yang paling relevan: {short(top)} karya {first_author(top)}, {where(top)}.")
    borrowed = [short(b) for b in results[1:] if b["status"] != "tersedia"]
    free = [b for b in results[1:] if b["status"] == "tersedia"]
    if top["status"] != "tersedia" and free:
        s.append(f"Kalau butuh cepat, {short(free[0])} tersedia di {free[0]['location']}.")
    elif borrowed:
        s.append(f"{borrowed[0]} sedang dipinjam.")
    if hidden_borrowed:
        s.append(f"{hidden_borrowed} buku lain yang cocok sedang dipinjam, jadi tidak saya tampilkan.")
    if cover < 0.5 and len(base) > 1:
        s.append("Sebagian kata kunci tidak muncul langsung, jadi saya cocokkan lewat topik terdekat.")
    return " ".join(s)

def not_found(query):
    return _pick(["Saya sudah menelusuri katalog tapi belum menemukan buku yang cocok. Coba kata kunci lain (mis. topik atau nama penulis), atau ajukan lewat menu Request Buku.",
                  "Belum ada buku yang cocok dengan itu di katalog. Coba ganti kata kuncinya, atau ajukan buku ini lewat menu Request Buku."], query)

def availability(b, alternatives):
    s = f"\"{b['title']}\" {where(b)}. Nomor panggil {b['call_number']}."
    if b["status"] != "tersedia":
        s += " Kamu bisa cek lagi nanti di meja layanan."
        if alternatives:
            s += " Sambil menunggu, ini judul sejenis yang tersedia."
    return s

def detail(b, sims):
    parts = [f"\"{b['title']}\" karya {first_author(b)}"
             + (f", terbit {b['year']}" if b.get("year") else "") + f", kategori {b['category']}."]
    parts.append(b["abstract"].split("Rating pembaca")[0].strip().split(". ", 1)[-1].rstrip(".") + "." if "Tema:" in b["abstract"] else b["abstract"])
    if b.get("rating"):
        parts.append(f"Rating pembaca {str(b['rating']).replace('.', ',')}/5.")
    parts.append(f"Status: {where(b)} (no. panggil {b['call_number']}).")
    if sims:
        parts.append("Buku sejenis ada di bawah.")
    return " ".join(parts)

def similar(anchor, books):
    lines = []
    for b in books:
        sh = shared_topics(anchor, b)
        lines.append(f"{short(b, 36)}" + (f" (sama-sama bertema {', '.join(sh)})" if sh else ""))
    return f"Kalau kamu suka \"{short(anchor)}\", coba: " + "; ".join(lines) + "."

def more(base, books):
    return f"Ini beberapa buku lain untuk \"{' '.join(base)}\": " + ", ".join(short(b, 36) for b in books) + "."

def ask_which():
    return "Maksudnya buku yang mana? Sebutkan judulnya, atau bilang \"yang pertama/kedua\" dari hasil sebelumnya."

def suggestions(kind, books=None):
    b = books[0] if books else None
    if kind == "search" and b:
        s = ["Yang pertama masih tersedia?", f"Cari yang mirip dengan {short(b, 28)}"]
        return s + (["Tampilkan yang lain"] if len(books) > 1 else [])
    if kind in ("detail", "availability", "similar") and b:
        return [f"Cari yang mirip dengan {short(b, 28)}", "Jam buka perpustakaan"]
    if kind == "more":
        return ["Yang pertama masih tersedia?", "Jam buka perpustakaan"]
    if kind == "none":
        return ["Request buku", "Novel fantasi populer", "Buku tentang machine learning"]
    return ["Rekomendasi novel fantasi", "Buku tentang machine learning", "Jam buka perpustakaan"]

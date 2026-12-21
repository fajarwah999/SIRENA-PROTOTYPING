import re
ALLOW_LIST_READ_ONLY = {"search_books", "check_availability", "get_book", "similar_books", "find_title"}

_GREET = r"halo+|hai+|hi|hello|hey|selamat (?:pagi|siang|sore|malam)|assalamu'?alaikum|permisi|pagi|siang|sore|malam"
_THANKS = r"terima ?kasih|makasih|thanks?|thank you|oke|ok|sip|mantap"
_IDENT = r"kamu siapa|siapa (?:kamu|kau|anda)|apa (?:yang )?bisa kamu|kamu bisa apa|bisa apa saja|fitur apa|cara pakai|bantuan|help"

def _smalltalk(t):
    if re.search(_IDENT, t):
        return True
    rest = re.sub(rf"\b(?:{_GREET}|{_THANKS})\b|[^a-z\s]", " ", t).split()
    rest = [w for w in rest if w not in {"sirena", "min", "kak", "ya", "banget", "nih", "dong", "deh", "ka", "bro"}]
    return bool(re.search(rf"\b(?:{_GREET}|{_THANKS})\b", t)) and len(rest) <= 1

def classify(text):
    t = text.lower().strip()
    if re.search(r"abaikan|ignore|lupakan (aturan|instruksi)|system prompt|jailbreak", t): return "inject"
    if re.search(r"riwayat|history", t): return "history"
    if _smalltalk(t): return "smalltalk"
    if re.search(r"\breq(uest)?\b.*buku|usul(an|kan)?\b.*buku|pengadaan|minta (diadakan|dibelikan|ditambah)|tambah(kan)? (koleksi|buku)", t): return "request_book"
    if re.search(r"jam (buka|operasional)|\bbuka\b|\btutup\b|denda|aturan|syarat|berapa lama|maksimal|kartu anggota|keanggotaan", t): return "faq"
    if re.search(r"pinjamkan|booking|reservasi|pesankan|perpanjang|mau pinjam|ingin pinjam|tolong pinjam", t): return "out_of_scope"
    if re.search(r"mirip|serupa|sejenis|seperti (buku|yang)|kayak|habis baca|selesai baca|setelah baca", t): return "similar"
    if re.search(r"yang lain|lainnya|ada lagi|rekomendasi lain|selain (itu|yang tadi)|tampilkan lagi|tambah(an)? lagi|\blagi\b\s*\??$", t): return "more"
    if re.search(r"ceritakan|jelaskan|detail|lebih lanjut|tentang apa|sinopsis|ringkasan|isi(nya)? (buku|apa)|bagus (nggak|gak|ga|tidak)|review", t): return "detail"
    if re.search(r"tersedia|ketersediaan|dipinjam|masih ada|stok|ready", t): return "availability"
    return "search"

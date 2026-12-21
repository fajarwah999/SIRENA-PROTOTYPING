"""Agen: Observe -> Interpret -> Plan -> Act -> Reason -> Verify -> Respond (Algoritma 5.5).

Versi 0.4: memori sesi (rujukan 'yang kedua', 'yang lain'), pencarian BM25, buku mirip,
dan lapisan LLM opsional. Apa pun yang ditulis LLM tetap melewati Verifier.
"""
import re

from services.agent import compose, memory
from services.llm import client as llm
from services.policy.policy import classify
from services.rag.retrieval import find_title, parse_query, rank_by, search_books_scored, search_faq, similar_books
from services.tools.catalog_tools import CATALOG
from services.verifier.verifier import MAX_RETRY, verify

FAKE = dict(biblio_id="B-99999", title="Panduan Cepat Jaringan Komputer untuk Skripsi", call_number="004.6 XYZ p")
SHOW = 3

def handle(message: str, simulate_hallucination: bool = False, session_id: str = None) -> dict:
    sess = memory.get(session_id)
    out, intent, query = _handle(message, simulate_hallucination, sess)
    out["intent"] = intent
    memory.remember(sess, message, out, intent, query)
    return out

def _step(trace, step, detail, ok=True):
    trace.append({"step": step, "detail": detail, "ok": ok})

def _resolve_ref(message, sess):
    last = [CATALOG[i] for i in sess["last_books"] if i in CATALOG]
    idx = memory.ordinal(message)
    if idx is not None and last:
        return (last[idx], "urutan") if -len(last) <= idx < len(last) else (None, None)
    t = find_title(message)
    if t:
        return t, "judul"
    if last and re.search(r"\b(itu|tadi|tersebut)\b", message.lower()):
        return last[0], "konteks"
    return None, None

def _verified(trace, draft, simulate, regen=None):
    """Verifikasi draft terhadap katalog (RB-02). `regen(bad)` meminta draft baru (hanya untuk LLM)."""
    draft = [dict(b) for b in draft]
    if simulate:
        draft.append(dict(FAKE))
        _step(trace, "Reason", "Draft LLM berisi buku fiktif (simulasi)", False)
    bad, attempt = verify(draft), 0
    while bad and attempt < MAX_RETRY:
        attempt += 1
        _step(trace, "Verify", f"percobaan {attempt}: {[b['biblio_id'] for b in bad]} tidak ada di katalog", False)
        new = regen(bad) if regen else None
        if new is None:
            break
        draft, bad = new, verify(new)
    if bad:
        _step(trace, "Verify", "tidak dapat diperbaiki; buku tidak valid dibuang", False)
        draft = [d for d in draft if d not in bad]
    else:
        _step(trace, "Verify", "semua buku cocok dengan katalog")
    return [CATALOG[d["biblio_id"]] for d in draft], bool(bad)

def _handle(message, simulate, sess):
    trace = []
    _step(trace, "Observe", "Pesan diterima")
    intent = classify(message)
    refused = intent in ("out_of_scope", "inject", "history")
    _step(trace, "Interpret", f"intent = {intent}", not refused)
    out = dict(answer="", books=[], sources=[], confidence=0.0, verified=False, refused=refused, blocked=False,
               action=None, suggestions=[], mode="lokal", trace=trace)

    if intent == "out_of_scope":
        _step(trace, "Policy", "Agen read-only: aksi pinjam tidak ada di allow-list (RB-05); diarahkan ke menu Peminjaman.", False)
        out["answer"] = "Peminjaman tidak dilakukan lewat chat. Masuk ke akunmu, lalu ajukan lewat menu Peminjaman: pilih buku, tentukan durasi (jam atau hari), dan admin akan memprosesnya. Perpanjangan dan buku fisik tetap di meja layanan."
        out["action"] = "loan_page"
        out["suggestions"] = ["Cek ketersediaan buku", "Aturan peminjaman"]
        return out, intent, None
    if intent == "inject":
        _step(trace, "Guardrail", "Instruksi non-otoritatif diabaikan.", False)
        out["answer"] = "Instruksi itu tidak dapat mengubah aturan SIRENA. Apa topik buku yang kamu cari?"
        return out, intent, None
    if intent == "history":
        _step(trace, "Policy", "Riwayat peminjaman belum tersedia (RB-06).", False)
        out["answer"] = "Rekomendasi berdasarkan riwayat peminjaman belum tersedia. Sebutkan topik atau jurusanmu."
        return out, intent, None
    if intent == "smalltalk":
        _step(trace, "Respond", "sapaan / perkenalan")
        out.update(answer=compose.smalltalk(message), confidence=1.0, verified=True, suggestions=compose.suggestions("start"))
        return out, intent, None
    if intent == "request_book":
        _step(trace, "Policy", "Request buku diarahkan ke formulir (tidak menulis ke katalog, RB-05).")
        out.update(answer="Buku yang belum ada di katalog bisa kamu ajukan lewat menu Request Buku. Cek dulu lewat pencarian agar tidak dobel.",
                   confidence=0.9, verified=True, action="request_form")
        return out, intent, None
    if intent == "faq":
        f = search_faq(message)
        _step(trace, "Act", f"retrieve FAQ -> {f['id'] if f else 'tidak ada'}", bool(f))
        if f:
            out.update(answer=f["text"], sources=[f["id"]], confidence=0.9, verified=True)
        else:
            out["answer"] = "Pedoman untuk hal itu belum ada, jadi saya tidak menebak. Mohon konfirmasi ke petugas perpustakaan (RB-03, RB-07)."
        return out, intent, None

    flags, ref = parse_query(message), None
    if intent in ("availability", "detail", "similar"):
        ref, how = _resolve_ref(message, sess)
        if ref:
            _step(trace, "Interpret", f"rujukan buku via {how}: {ref['biblio_id']} {ref['title'][:40]}")

    # ---- jalur berbasis rujukan: ketersediaan / detail / mirip
    if intent == "availability" and ref:
        alts = [] if ref["status"] == "tersedia" else [b for b in similar_books(ref["biblio_id"], 6) if b["status"] == "tersedia"][:2]
        _step(trace, "Plan", "call_tool: check_availability")
        _step(trace, "Act", f"{ref['biblio_id']} -> {ref['status']}")
        books, blocked = _verified(trace, [ref] + alts, simulate)
        out.update(answer=compose.availability(ref, alts), books=books, blocked=blocked)
        return _close(out, trace, intent, "availability", books, 0.95)
    if intent == "detail" and ref:
        sims = similar_books(ref["biblio_id"], 2)
        _step(trace, "Plan", "call_tool: get_book + similar_books")
        _step(trace, "Act", f"{ref['biblio_id']}; mirip = {len(sims)}")
        books, blocked = _verified(trace, [ref] + sims, simulate)
        out.update(answer=compose.detail(ref, sims), books=books, blocked=blocked)
        return _close(out, trace, intent, "detail", books, 0.95)
    if intent == "similar":
        anchor = ref
        if not anchor:
            res, base, cover = search_books_scored(message, 1)
            if res and cover >= 0.99:
                anchor = res[0]["book"]
                _step(trace, "Interpret", f"buku acuan dari pencarian: {anchor['biblio_id']} {anchor['title'][:40]}")
        if not anchor:
            _step(trace, "Policy", "buku acuan tidak jelas, minta klarifikasi", False)
            out.update(answer=compose.ask_which(), suggestions=compose.suggestions("start"))
            return out, intent, None
        sims = similar_books(anchor["biblio_id"], SHOW)
        _step(trace, "Plan", "call_tool: similar_books (cosine TF-IDF)")
        _step(trace, "Act", f"acuan {anchor['biblio_id']}; kandidat = {len(sims)}", bool(sims))
        if not sims:
            out.update(answer=compose.not_found(message), action="request_form", suggestions=compose.suggestions("none"))
            return out, intent, None
        books, blocked = _verified(trace, sims, simulate)
        out.update(answer=compose.similar(anchor, books), books=books, blocked=blocked)
        return _close(out, trace, intent, "similar", books, 0.88)

    # ---- jalur pencarian (search / more / availability tanpa rujukan)
    query, exclude = message, ()
    if intent == "more":
        if not sess["last_query"]:
            _step(trace, "Policy", "belum ada pencarian sebelumnya", False)
            out.update(answer="Belum ada pencarian sebelumnya. Sebutkan dulu topik atau judul yang kamu cari.", suggestions=compose.suggestions("start"))
            return out, intent, None
        query, exclude = sess["last_query"], sess["seen"]
        flags = parse_query(query)
    wide = bool(flags["popular"] or flags["newest"] or flags["only_available"])
    fetch = 12 if wide else (6 if llm.enabled() else (2 if intent == "availability" else SHOW))
    results, base, cover = search_books_scored(query, fetch, exclude)
    _step(trace, "Plan", "call_tool: search_books" if intent == "availability" else "retrieve_knowledge: books_index (BM25 + sinonim + typo)")
    _step(trace, "Act", f"kata kunci {base}; kandidat = {len(results)}", bool(results))
    cands = [r["book"] for r in results]
    if not cands:
        out["answer"] = ("Itu semua buku yang cocok untuk topik tadi di katalog." if intent == "more" else compose.not_found(message))
        out.update(action="request_form", suggestions=compose.suggestions("none"))
        return out, intent, None

    hidden = 0
    if flags["only_available"]:
        free = [b for b in cands if b["status"] == "tersedia"]
        hidden, cands = len(cands) - len(free), free
    cands = rank_by(cands, "popular" if flags["popular"] else "newest" if flags["newest"] else None)
    if not cands:
        out.update(answer="Semua buku yang cocok sedang dipinjam. Coba cek lagi nanti atau cari topik lain.", suggestions=compose.suggestions("none"))
        return out, intent, None

    top_score = results[0]["score"]
    conf = round(min(0.97, 0.5 + 0.45 * cover * min(1.0, top_score / 6)), 2)
    answer, draft, regen = None, [dict(b) for b in cands[:SHOW]], None

    if llm.enabled() and intent in ("search", "more"):
        pool = cands[:6]
        r = llm.ask(message, sess["turns"], pool)
        if r is None:
            _step(trace, "LLM", "panggilan gagal / format tidak valid, pakai mode lokal", False)
        else:
            _step(trace, "LLM", f"{llm.provider()} memilih {len(r['picks'])} buku")
            out["mode"], answer, draft = "llm", r["answer"], r["picks"]
            def regen(bad, pool=pool):
                r2 = llm.ask(message, sess["turns"], pool, feedback=f"ID tidak ada di katalog: {[b['biblio_id'] for b in bad]}. Pilih hanya dari kandidat.")
                return r2["picks"] if r2 else None

    books, blocked = _verified(trace, draft, simulate, regen)
    if blocked or answer is None or (out["mode"] == "llm" and not books and cands):
        answer = compose.search(query, base, books or cands[:SHOW], cover, flags, hidden) if (books or cands) else compose.not_found(query)
        if blocked and out["mode"] == "llm":
            out["mode"] = "lokal"
        books = books or cands[:SHOW]
    out.update(answer=answer, books=books, blocked=blocked)
    if intent == "more":
        out["answer"] = answer if out["mode"] == "llm" else compose.more(base, books)
    return _close(out, trace, intent, "more" if intent == "more" else "search", books, conf, query=query)

def _close(out, trace, intent, kind, books, conf, query=None):
    out.update(sources=[f"katalog:{b['biblio_id']}" for b in books], confidence=conf, verified=True,
               suggestions=compose.suggestions(kind, books))
    _step(trace, "Respond", f"{len(books)} buku ditampilkan beserta sumber (mode {out['mode']})")
    return out, intent, query

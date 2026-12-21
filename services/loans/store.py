"""Modul Peminjaman: pengajuan, persetujuan admin, jatuh tempo (jam/hari), pengembalian.

Alur: user mengajukan (menunggu) -> admin menyetujui/menyerahkan buku (dipinjam, jam mulai berjalan)
-> admin menandai kembali (dikembalikan). Agen chat tetap read-only; peminjaman hanya lewat modul ini.
Aturan mengikuti FAQ-2 dan FAQ-3: maksimal 3 buku, durasi maksimal 7 hari, denda Rp1.000 per hari terlambat.
"""
import json, math, os, threading, time
from pathlib import Path

from services.tools.catalog_tools import CATALOG

FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "loans.json"
MAX_ACTIVE = 3
UNITS = {"jam": 3600, "hari": 86400}
LIMITS = {"jam": (1, 168), "hari": (1, 7)}  # 168 jam = 7 hari
DENDA_PER_HARI = 1000
OPEN = ("menunggu", "dipinjam")
_lock = threading.RLock()

def rules():
    return {"max_aktif": MAX_ACTIVE, "satuan": {u: {"min": a, "max": b} for u, (a, b) in LIMITS.items()},
            "maks_hari": 7, "denda_per_hari": DENDA_PER_HARI}

def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def _save(rows):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, FILE)

def _view(l, now):
    out = dict(l)
    if l["status"] == "dipinjam":
        left = l["due_at"] - now
        out["sisa_detik"] = max(0, int(left))
        out["terlambat"] = left < 0
        out["telat_detik"] = max(0, int(-left))
        out["denda"] = math.ceil(-left / 86400) * DENDA_PER_HARI if left < 0 else 0
    else:
        out["terlambat"], out["denda"] = False, l.get("denda_akhir", 0)
    return out

def _find(rows, loan_id):
    l = next((x for x in rows if x["id"] == loan_id), None)
    if not l:
        raise LookupError("Peminjaman tidak ditemukan")
    return l

def request_loan(username, biblio_id, value, unit, now=None):
    now = int(now or time.time())
    if unit not in UNITS:
        raise ValueError("Satuan harus 'jam' atau 'hari'")
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError("Durasi harus berupa angka")
    lo, hi = LIMITS[unit]
    if not lo <= value <= hi:
        raise ValueError(f"Durasi {unit} harus antara {lo} dan {hi} (maksimal 7 hari)")
    book = CATALOG.get(biblio_id)
    if not book:
        raise LookupError("Buku tidak ditemukan")
    if book["status"] != "tersedia":
        raise ValueError("Buku sedang dipinjam")
    with _lock:
        rows = _load()
        mine = [l for l in rows if l["username"] == username and l["status"] in OPEN]
        if len(mine) >= MAX_ACTIVE:
            raise ValueError(f"Maksimal {MAX_ACTIVE} peminjaman aktif (menunggu + dipinjam)")
        if any(l["biblio_id"] == biblio_id for l in mine):
            raise ValueError("Kamu sudah mengajukan atau meminjam buku ini")
        loan = {"id": f"L-{len(rows) + 1:04d}", "username": username, "biblio_id": biblio_id, "title": book["title"],
                "duration_value": value, "unit": unit, "duration_s": value * UNITS[unit], "status": "menunggu",
                "requested_at": now, "approved_at": None, "due_at": None, "returned_at": None, "handled_by": None, "note": ""}
        rows.append(loan)
        _save(rows)
        return _view(loan, now)

def approve(loan_id, admin, now=None):
    now = int(now or time.time())
    with _lock:
        rows = _load(); l = _find(rows, loan_id)
        if l["status"] != "menunggu":
            raise ValueError("Hanya pengajuan berstatus menunggu yang dapat disetujui")
        book = CATALOG.get(l["biblio_id"])
        if not book or book["status"] != "tersedia":
            raise ValueError("Buku sedang dipinjam, tidak bisa disetujui")
        l.update(status="dipinjam", approved_at=now, due_at=now + l["duration_s"], handled_by=admin)
        book["status"] = "dipinjam"
        _save(rows)
        return _view(l, now)

def reject(loan_id, admin, reason="", now=None):
    now = int(now or time.time())
    with _lock:
        rows = _load(); l = _find(rows, loan_id)
        if l["status"] != "menunggu":
            raise ValueError("Hanya pengajuan berstatus menunggu yang dapat ditolak")
        l.update(status="ditolak", handled_by=admin, note=(reason or "")[:200], returned_at=None)
        _save(rows)
        return _view(l, now)

def cancel(loan_id, username, now=None):
    now = int(now or time.time())
    with _lock:
        rows = _load(); l = _find(rows, loan_id)
        if l["username"] != username:
            raise PermissionError("Bukan peminjaman milikmu")
        if l["status"] != "menunggu":
            raise ValueError("Hanya pengajuan berstatus menunggu yang dapat dibatalkan")
        l["status"] = "dibatalkan"
        _save(rows)
        return _view(l, now)

def return_book(loan_id, admin, now=None):
    now = int(now or time.time())
    with _lock:
        rows = _load(); l = _find(rows, loan_id)
        if l["status"] != "dipinjam":
            raise ValueError("Hanya buku berstatus dipinjam yang dapat dikembalikan")
        late = max(0, now - l["due_at"])
        l.update(status="dikembalikan", returned_at=now, handled_by=admin, denda_akhir=math.ceil(late / 86400) * DENDA_PER_HARI)
        book = CATALOG.get(l["biblio_id"])
        if book:
            book["status"] = "tersedia"
        _save(rows)
        return _view(l, now)

def list_loans(username=None, status=None, now=None):
    now = int(now or time.time())
    out = [_view(l, now) for l in _load() if (not username or l["username"] == username)]
    if status == "terlambat":
        out = [l for l in out if l["terlambat"]]
    elif status:
        out = [l for l in out if l["status"] == status]
    return sorted(out, key=lambda l: -l["requested_at"])

def summary(now=None):
    ls = list_loans(now=now)
    return {"total": len(ls), "menunggu": sum(l["status"] == "menunggu" for l in ls),
            "dipinjam": sum(l["status"] == "dipinjam" for l in ls), "terlambat": sum(l["terlambat"] for l in ls),
            "dikembalikan": sum(l["status"] == "dikembalikan" for l in ls)}

def apply_to_catalog():
    """Saat server mulai: buku yang masih dipinjam menurut data peminjaman ditandai 'dipinjam'."""
    for l in _load():
        if l["status"] == "dipinjam" and l["biblio_id"] in CATALOG:
            CATALOG[l["biblio_id"]]["status"] = "dipinjam"

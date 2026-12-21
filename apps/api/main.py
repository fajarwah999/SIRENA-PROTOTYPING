"""API SIRENA. Jalankan dari folder utama proyek:  uvicorn apps.api.main:app --reload"""
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from services.activity import store as activity
from services.agent import memory
from services.auth import store as auth
from services.covers import fetch as cover_fetch
from services.covers.svg import cover_svg
from services.loans import store as loans
from services.agent.agent import handle
from services.llm import client as llm
from services.rag.retrieval import FAQ, search_books, similar_books
from services.requests import store
from services.tools.catalog_tools import categories, check_availability, dataset_info, get_book, list_books, stats

WEB = Path(__file__).resolve().parents[1] / "web" / "index.html"
LOGO = WEB.with_name("logo.svg")
app = FastAPI(title="SIRENA API", version="0.6.0")
loans.apply_to_catalog()  # buku yang masih dipinjam tetap berstatus dipinjam setelah server restart

class ChatIn(BaseModel):
    session_id: str = Field(default="s-0001", max_length=64)
    message: str = Field(min_length=1, max_length=500)
    simulate_hallucination: bool = False
    user_id: Optional[str] = Field(default=None, max_length=64)

class ActivityIn(BaseModel):
    user_id: str = Field(max_length=64)
    type: str = Field(pattern="^(view|search)$")
    book_id: Optional[str] = Field(default=None, max_length=20)
    query: Optional[str] = Field(default=None, max_length=120)

class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    name: str = Field(min_length=2, max_length=60)
    password: str = Field(min_length=6, max_length=128)

class LoginIn(BaseModel):
    username: str = Field(max_length=32)
    password: str = Field(max_length=128)

class LoanIn(BaseModel):
    biblio_id: str = Field(max_length=20)
    value: int
    unit: str = Field(max_length=10)

class RejectIn(BaseModel):
    reason: str = Field(default="", max_length=200)

class RequestIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    author: str = Field(default="", max_length=150)
    requester: str = Field(min_length=2, max_length=80)
    contact: str = Field(default="", max_length=120)
    reason: str = Field(default="", max_length=500)

def current_user(authorization: Optional[str] = Header(default=None)):
    """Pengguna dari header 'Authorization: Bearer <token>', atau None bila tidak ada/kedaluwarsa."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    return auth.verify_token(authorization[7:].strip())

def require_user(user=Depends(current_user)):
    if not user:
        raise HTTPException(401, "Silakan masuk terlebih dahulu")
    return user

def require_admin(user=Depends(require_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Khusus admin")
    return user

def _loan_call(fn, *a):
    try:
        return fn(*a)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(409 if "sedang dipinjam" in str(e) else 422, str(e))

@app.get("/", include_in_schema=False)
def home():
    # no-cache supaya perubahan UI langsung terlihat setelah file diganti
    return FileResponse(WEB, headers={"Cache-Control": "no-cache"})


@app.get("/logo.svg", include_in_schema=False)
def logo():
    return FileResponse(LOGO, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})

@app.post("/api/v1/chat")
def chat(body: ChatIn, user=Depends(current_user)):
    out = handle(body.message, body.simulate_hallucination, body.session_id)
    name = user["username"] if user else None
    if body.user_id and out["books"] and out.get("intent") in ("search", "more", "similar"):
        _, base = search_books(body.message, 1)
        if base:
            activity.record(body.user_id, "search", query=" ".join(base), name=name)
        for b in out["books"]:
            activity.record(body.user_id, "shown", book_id=b["biblio_id"], name=name)
    return out

@app.delete("/api/v1/chat/{session_id}")
def chat_reset(session_id: str):
    """Hapus memori percakapan satu sesi."""
    return {"reset": memory.reset(session_id)}

# Catatan: rute statis harus didefinisikan sebelum /books/{biblio_id}
@app.get("/api/v1/books")
def books_list(category: Optional[str] = None, status: Optional[str] = None, q: Optional[str] = None,
               sort: Optional[str] = None, page: int = 1, per_page: int = 12):
    return list_books(category, status, q, sort, page, per_page)

@app.get("/api/v1/books/categories")
def books_categories():
    return {"categories": categories()}

@app.get("/api/v1/books/search")
def books_search(q: str):
    results, _ = search_books(q, 5)
    return {"results": results}

@app.get("/api/v1/books/{biblio_id}")
def book_detail(biblio_id: str):
    b = get_book(biblio_id)
    if not b:
        raise HTTPException(404, "Buku tidak ditemukan")
    return b

COVERS_DIR = Path(__file__).resolve().parents[2] / "data" / "covers"


@app.get("/api/v1/books/{biblio_id}/cover")
def book_cover_best(biblio_id: str):
    """Foto sampul asli bila sudah diunduh (scripts/download_covers.py), selain itu sampul buatan sistem."""
    b = get_book(biblio_id)
    if not b:
        raise HTTPException(404, "Buku tidak ditemukan")
    f = COVERS_DIR / f"{b['biblio_id']}.jpg"
    if not f.is_file():
        data = cover_fetch.try_fetch(b)  # unduh otomatis sekali, lalu disimpan untuk berikutnya
        if data:
            try:
                COVERS_DIR.mkdir(parents=True, exist_ok=True)
                tmp = f.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(f)
            except OSError:
                return Response(data, media_type="image/jpeg")
    if f.is_file():
        return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
    return Response(cover_svg(b), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/v1/books/{biblio_id}/cover.svg")
def book_cover(biblio_id: str):
    b = get_book(biblio_id)
    if not b:
        raise HTTPException(404, "Buku tidak ditemukan")
    return Response(cover_svg(b), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/v1/books/{biblio_id}/similar")
def book_similar(biblio_id: str, limit: int = 4):
    if not get_book(biblio_id):
        raise HTTPException(404, "Buku tidak ditemukan")
    return {"results": similar_books(biblio_id, min(max(limit, 1), 10))}

@app.get("/api/v1/books/{biblio_id}/availability")
def book_availability(biblio_id: str):
    r = check_availability(biblio_id)
    if not r:
        raise HTTPException(404, "Buku tidak ditemukan")
    return r

@app.get("/api/v1/stats")
def get_stats():
    return {**stats(), "request": store.count()}

@app.get("/api/v1/faq")
def faq():
    return {"items": FAQ}

@app.get("/api/v1/requests")
def requests_list():
    return {"items": store.list_requests()}

@app.post("/api/v1/requests")
def requests_create(body: RequestIn):
    result, data = store.create_request(body.title, body.author, body.requester, body.contact, body.reason)
    return {"result": result, "data": data}

@app.post("/api/v1/requests/{req_id}/vote")
def requests_vote(req_id: str):
    r = store.vote(req_id)
    if not r:
        raise HTTPException(404, "Request tidak ditemukan")
    return r

@app.get("/api/v1/health")
def health():
    return {"status": "ok", "llm": llm.provider(), "mode": "llm" if llm.enabled() else "lokal"}


# ---------- populer, sedang dicari, riwayat & rekomendasi pribadi ----------
@app.get("/api/v1/popular")
def popular(category: Optional[str] = None, limit: int = 8):
    return {"items": activity.popular(min(max(limit, 1), 20), category)}

@app.get("/api/v1/trending")
def trending(limit: int = 8):
    return {**activity.trending(min(max(limit, 1), 20)), "queries": activity.trending_queries()}

@app.post("/api/v1/activity")
def log_activity(body: ActivityIn, user=Depends(current_user)):
    ok = activity.record(body.user_id, body.type, body.book_id, body.query, name=user["username"] if user else None)
    if not ok:
        raise HTTPException(422, "Aktivitas tidak valid")
    return {"saved": True}

def _uid(user_id: str):
    if not activity.valid_user(user_id):
        raise HTTPException(422, "user_id tidak valid (8-64 karakter huruf/angka/_/-)")
    return user_id

@app.get("/api/v1/users/{user_id}/history")
def user_history(user_id: str):
    return activity.history(_uid(user_id))

@app.delete("/api/v1/users/{user_id}/history")
def user_history_clear(user_id: str):
    return {"deleted": activity.clear_history(_uid(user_id))}

@app.get("/api/v1/users/{user_id}/recommendations")
def user_recommendations(user_id: str, limit: int = 8):
    return activity.recommendations(_uid(user_id), min(max(limit, 1), 20))


@app.get("/api/v1/dataset")
def dataset():
    """Asal-usul data: sumber, lisensi, mana yang asli dan mana yang simulasi."""
    return dataset_info()


# ---------- akun & masuk ----------
@app.post("/api/v1/auth/register")
def register(body: RegisterIn):
    try:
        u = auth.register(body.username, body.name, body.password)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"token": auth.make_token(u), "user": u}

@app.post("/api/v1/auth/login")
def login(body: LoginIn):
    try:
        u = auth.authenticate(body.username, body.password)
    except PermissionError as e:
        raise HTTPException(429, str(e))
    if not u:
        raise HTTPException(401, "Username atau password salah")
    return {"token": auth.make_token(u), "user": u}

@app.get("/api/v1/auth/me")
def me(user=Depends(require_user)):
    return {"user": user}

@app.get("/api/v1/me/history")
def my_history(user=Depends(require_user)):
    return activity.history_by_name(user["username"])

# ---------- peminjaman ----------
@app.get("/api/v1/loans/rules")
def loan_rules():
    return loans.rules()

@app.post("/api/v1/loans")
def loan_create(body: LoanIn, user=Depends(require_user)):
    return _loan_call(loans.request_loan, user["username"], body.biblio_id, body.value, body.unit)

@app.get("/api/v1/loans")
def loan_list(status: Optional[str] = None, username: Optional[str] = None, user=Depends(require_user)):
    """User melihat peminjamannya sendiri; admin melihat semua (bisa disaring status/username)."""
    if user["role"] == "admin":
        return {"items": loans.list_loans(username, status), "summary": loans.summary(), "admin": True}
    return {"items": loans.list_loans(user["username"], status), "admin": False}

@app.post("/api/v1/loans/{loan_id}/cancel")
def loan_cancel(loan_id: str, user=Depends(require_user)):
    return _loan_call(loans.cancel, loan_id, user["username"])

@app.post("/api/v1/loans/{loan_id}/approve")
def loan_approve(loan_id: str, admin=Depends(require_admin)):
    return _loan_call(loans.approve, loan_id, admin["username"])

@app.post("/api/v1/loans/{loan_id}/reject")
def loan_reject(loan_id: str, body: RejectIn, admin=Depends(require_admin)):
    return _loan_call(loans.reject, loan_id, admin["username"], body.reason)

@app.post("/api/v1/loans/{loan_id}/return")
def loan_return(loan_id: str, admin=Depends(require_admin)):
    return _loan_call(loans.return_book, loan_id, admin["username"])

# ---------- admin ----------
@app.get("/api/v1/admin/analytics")
def admin_analytics(days: Optional[int] = None, admin=Depends(require_admin)):
    d = days if days and 0 < days <= 365 else None
    return {"loans": loans.summary(), "users": len(auth.list_users()), "top_books": activity.top_books(15, d),
            "top_queries": activity.top_queries(15, d), "search_log": activity.search_log(40), "days": d}

@app.get("/api/v1/admin/users")
def admin_users(admin=Depends(require_admin)):
    return {"items": auth.list_users()}


# ---------- peringkat publik (mahasiswa dan tamu) ----------
@app.get("/api/v1/most-searched")
def most_searched(days: Optional[int] = None, limit: int = 15):
    """Buku dan kata kunci paling dicari. Hanya angka agregat; identitas pengguna tidak ditampilkan."""
    d = days if days and 0 < days <= 365 else None
    return {"items": activity.most_searched(min(max(limit, 1), 30), d), "days": d,
            "queries": [{"query": q["query"], "count": q["count"]} for q in activity.top_queries(10, d)]}

import math, time
import pytest
from fastapi.testclient import TestClient
from apps.api.main import app
from services.activity import store as activity
from services.auth import store as auth
from services.loans import store as loans
from services.tools.catalog_tools import CATALOG

c = TestClient(app)

@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "FILE", tmp_path / "users.json")
    monkeypatch.setattr(auth, "SECRET_FILE", tmp_path / "secret.key")
    monkeypatch.setattr(loans, "FILE", tmp_path / "loans.json")
    monkeypatch.setattr(activity, "FILE", tmp_path / "activity.json")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    auth._fails.clear()
    before = {k: b["status"] for k, b in CATALOG.items()}
    yield
    for k, st in before.items():
        CATALOG[k]["status"] = st

def login(u, p):
    r = c.post("/api/v1/auth/login", json={"username": u, "password": p})
    return r, {"Authorization": "Bearer " + r.json().get("token", "")}

def admin():
    return login("admin", "admin123")[1]

def student():
    return login("pengunjung", "pengunjung123")[1]

def free_books(n=1):
    return [k for k, b in CATALOG.items() if b["status"] == "tersedia"][:n]

# ---------------------------------------------------------------- akun
def test_seed_accounts_hash_passwords():
    auth.users()
    raw = auth.FILE.read_text(encoding="utf-8")
    assert "admin123" not in raw and "pengunjung123" not in raw and '"role": "admin"' in raw

def test_login_ok_wrong_and_roles():
    r, _ = login("admin", "admin123")
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    assert login("pengunjung", "pengunjung123")[0].json()["user"]["role"] == "user"
    assert login("admin", "salah")[0].status_code == 401
    assert login("tidakada", "apapun")[0].status_code == 401

def test_login_rate_limit():
    for _ in range(5):
        assert login("admin", "salah")[0].status_code == 401
    assert login("admin", "admin123")[0].status_code == 429

def test_register_is_always_user_and_validates():
    r = c.post("/api/v1/auth/register", json={"username": "Budi.S", "name": "Budi Santoso", "password": "rahasia1"})
    assert r.status_code == 200 and r.json()["user"] == {"username": "budi.s", "name": "Budi Santoso", "role": "user"}
    assert c.post("/api/v1/auth/register", json={"username": "budi.s", "name": "Budi", "password": "rahasia1"}).status_code == 422
    assert c.post("/api/v1/auth/register", json={"username": "x y", "name": "Budi", "password": "rahasia1"}).status_code == 422
    assert c.post("/api/v1/auth/register", json={"username": "admin2", "name": "Budi", "password": "123"}).status_code == 422
    assert login("budi.s", "rahasia1")[0].status_code == 200

def test_token_tamper_and_expiry():
    u = auth.public(auth.get_user("admin"))
    t = auth.make_token(u)
    assert auth.verify_token(t)["role"] == "admin"
    assert auth.verify_token(t[:-3] + "AAA") is None
    assert auth.verify_token(auth.make_token(u, now=time.time() - 9 * 3600)) is None
    assert c.get("/api/v1/auth/me").status_code == 401
    assert c.get("/api/v1/auth/me", headers={"Authorization": "Bearer palsu"}).status_code == 401

# ---------------------------------------------------------------- peminjaman
def test_full_loan_flow_changes_book_status():
    bid = free_books()[0]
    s, a = student(), admin()
    r = c.post("/api/v1/loans", json={"biblio_id": bid, "value": 3, "unit": "hari"}, headers=s)
    assert r.status_code == 200 and r.json()["status"] == "menunggu" and CATALOG[bid]["status"] == "tersedia"
    lid = r.json()["id"]
    ok = c.post(f"/api/v1/loans/{lid}/approve", headers=a).json()
    assert ok["status"] == "dipinjam" and ok["due_at"] - ok["approved_at"] == 3 * 86400 and CATALOG[bid]["status"] == "dipinjam"
    assert c.post("/api/v1/loans", json={"biblio_id": bid, "value": 1, "unit": "hari"}, headers=a).status_code == 409
    back = c.post(f"/api/v1/loans/{lid}/return", headers=a).json()
    assert back["status"] == "dikembalikan" and CATALOG[bid]["status"] == "tersedia"

def test_duration_rules():
    bid = free_books()[0]
    s = student()
    for v, u in [(0, "jam"), (169, "jam"), (8, "hari"), (0, "hari"), (2, "menit")]:
        assert c.post("/api/v1/loans", json={"biblio_id": bid, "value": v, "unit": u}, headers=s).status_code == 422, (v, u)
    assert c.post("/api/v1/loans", json={"biblio_id": bid, "value": 168, "unit": "jam"}, headers=s).status_code == 200

def test_limits_duplicates_and_unavailable():
    b1, b2, b3, b4 = free_books(4)
    s = student()
    assert c.post("/api/v1/loans", json={"biblio_id": b1, "value": 1, "unit": "jam"}, headers=s).status_code == 200
    assert c.post("/api/v1/loans", json={"biblio_id": b1, "value": 1, "unit": "jam"}, headers=s).status_code == 422  # dobel
    for b in (b2, b3):
        assert c.post("/api/v1/loans", json={"biblio_id": b, "value": 1, "unit": "jam"}, headers=s).status_code == 200
    assert c.post("/api/v1/loans", json={"biblio_id": b4, "value": 1, "unit": "jam"}, headers=s).status_code == 422  # lebih dari 3
    busy = next(k for k, b in CATALOG.items() if b["status"] == "dipinjam")
    assert c.post("/api/v1/loans", json={"biblio_id": busy, "value": 1, "unit": "jam"}, headers=admin()).status_code == 409

def test_overdue_and_fine_follow_faq():
    bid = free_books()[0]
    t0 = 1_800_000_000
    l = loans.request_loan("pengunjung", bid, 1, "hari", now=t0)
    loans.approve(l["id"], "admin", now=t0)
    now = t0 + 3 * 86400 + 3600  # terlambat 2 hari 1 jam
    v = loans.list_loans(now=now)[0]
    assert v["terlambat"] and v["telat_detik"] == 2 * 86400 + 3600 and v["denda"] == 3 * 1000
    assert loans.summary(now=now)["terlambat"] == 1
    assert loans.list_loans(status="terlambat", now=now)[0]["id"] == l["id"]
    assert loans.return_book(l["id"], "admin", now=now)["denda"] == 3000
    on_time = loans.request_loan("pengunjung", free_books(2)[1], 2, "jam", now=t0)
    loans.approve(on_time["id"], "admin", now=t0)
    v2 = next(x for x in loans.list_loans(now=t0 + 3600) if x["id"] == on_time["id"])
    assert v2["sisa_detik"] == 3600 * 1 and not v2["terlambat"]

def test_permissions():
    bid = free_books()[0]
    s, a = student(), admin()
    lid = c.post("/api/v1/loans", json={"biblio_id": bid, "value": 1, "unit": "hari"}, headers=s).json()["id"]
    assert c.post(f"/api/v1/loans/{lid}/approve", headers=s).status_code == 403   # user bukan admin
    assert c.post(f"/api/v1/loans/{lid}/approve").status_code == 401              # tamu
    assert c.get("/api/v1/loans").status_code == 401
    other = c.post("/api/v1/auth/register", json={"username": "orang.lain", "name": "Orang Lain", "password": "rahasia1"}).json()["token"]
    oh = {"Authorization": "Bearer " + other}
    assert c.get("/api/v1/loans", headers=oh).json()["items"] == []               # tidak melihat milik orang
    assert c.post(f"/api/v1/loans/{lid}/cancel", headers=oh).status_code == 403
    assert len(c.get("/api/v1/loans", headers=s).json()["items"]) == 1
    assert c.get("/api/v1/loans", headers=a).json()["admin"] is True
    assert c.post(f"/api/v1/loans/{lid}/cancel", headers=s).json()["status"] == "dibatalkan"
    assert c.post("/api/v1/loans/L-9999/approve", headers=a).status_code == 404

def test_reject_and_state_guards():
    b1, b2 = free_books(2)
    s, a = student(), admin()
    lid = c.post("/api/v1/loans", json={"biblio_id": b1, "value": 1, "unit": "hari"}, headers=s).json()["id"]
    assert c.post(f"/api/v1/loans/{lid}/return", headers=a).status_code == 422          # belum dipinjam
    r = c.post(f"/api/v1/loans/{lid}/reject", json={"reason": "Stok dikunci dosen"}, headers=a).json()
    assert r["status"] == "ditolak" and r["note"] == "Stok dikunci dosen" and CATALOG[b1]["status"] == "tersedia"
    assert c.post(f"/api/v1/loans/{lid}/approve", headers=a).status_code == 422

def test_loans_survive_restart():
    bid = free_books()[0]
    l = loans.request_loan("pengunjung", bid, 1, "hari")
    loans.approve(l["id"], "admin")
    CATALOG[bid]["status"] = "tersedia"   # simulasi server baru memuat katalog mentah
    loans.apply_to_catalog()
    assert CATALOG[bid]["status"] == "dipinjam"

# ---------------------------------------------------------------- analitik admin
def test_admin_analytics_and_access():
    a, s = admin(), student()
    b1, b2 = free_books(2)
    for _ in range(3):
        c.post("/api/v1/activity", json={"user_id": "anon-device-0001", "type": "view", "book_id": b1}, headers=s)
    c.post("/api/v1/activity", json={"user_id": "anon-device-0002", "type": "view", "book_id": b2})
    c.post("/api/v1/chat", json={"session_id": "an-1", "user_id": "anon-device-0001", "message": "novel fantasi dengan naga"}, headers=s)
    d = c.get("/api/v1/admin/analytics", headers=a).json()
    assert d["top_books"][0]["biblio_id"] == b1 and d["top_books"][0]["dilihat"] == 3 and d["top_books"][0]["total"] >= 3
    assert any(r["query"] == "novel fantasi naga" for r in d["top_queries"])
    assert d["search_log"][0]["pengguna"] == "pengunjung" and d["users"] == 2
    assert c.get("/api/v1/admin/analytics", headers=s).status_code == 403
    assert c.get("/api/v1/admin/analytics").status_code == 401
    assert c.get("/api/v1/admin/users", headers=s).status_code == 403
    assert {u["username"] for u in c.get("/api/v1/admin/users", headers=a).json()["items"]} == {"admin", "pengunjung"}
    assert "pw" not in c.get("/api/v1/admin/users", headers=a).text

def test_my_history_is_tied_to_account():
    s = student()
    bid = free_books()[0]
    c.post("/api/v1/activity", json={"user_id": "anon-device-0003", "type": "view", "book_id": bid}, headers=s)
    h = c.get("/api/v1/me/history", headers=s).json()
    assert [b["biblio_id"] for b in h["viewed"]] == [bid]

def test_chat_loan_request_points_to_loan_menu():
    r = c.post("/api/v1/chat", json={"session_id": "ln-1", "message": "tolong pinjamkan buku Clean Code"}).json()
    assert r["refused"] and r["action"] == "loan_page" and "Peminjaman" in r["answer"]

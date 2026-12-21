"""Akun, peran (admin / user), dan token masuk. Hanya pustaka standar Python.

- Password disimpan sebagai hash scrypt + salt acak (tidak pernah disimpan polos).
- Token masuk: payload JSON bertanda tangan HMAC-SHA256, berlaku 8 jam.
- Percobaan masuk dibatasi: 5 kegagalan per username dalam 5 menit.
- Akun awal dibuat saat pertama dijalankan: admin dan pengunjung (demo).
  GANTI password-nya lewat env ADMIN_USERNAME / ADMIN_PASSWORD sebelum dipakai di luar demo.
"""
import base64, hashlib, hmac, json, os, re, secrets, threading, time
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "processed"
FILE = DATA / "users.json"
SECRET_FILE = DATA / "secret.key"
TOKEN_TTL = 8 * 3600
MAX_FAILS, FAIL_WINDOW = 5, 300
USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,32}$")
_lock = threading.RLock()
_fails = {}

def _atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)

def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return salt.hex() + "$" + h.hex()

def verify_password(password, stored):
    try:
        salt_hex, h_hex = stored.split("$")
        calc = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(calc.hex(), h_hex)
    except (ValueError, AttributeError):
        return False

_DUMMY = None

def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None

def _save(rows):
    _atomic_write(FILE, json.dumps(rows, ensure_ascii=False, indent=2))

def _new(username, name, role, password):
    return {"username": username, "name": name, "role": role, "pw": hash_password(password), "created": int(time.time())}

def users():
    with _lock:
        rows = _load()
        if rows is None:  # pertama kali: buat akun awal
            rows = [_new(os.getenv("ADMIN_USERNAME", "admin").lower(), "Administrator", "admin", os.getenv("ADMIN_PASSWORD", "admin123")),
                    _new("pengunjung", "Pengunjung Demo", "user", "pengunjung123")]
            _save(rows)
        return rows

def public(u):
    return {"username": u["username"], "name": u["name"], "role": u["role"]}

def get_user(username):
    username = (username or "").strip().lower()
    return next((u for u in users() if u["username"] == username), None)

def register(username, name, password):
    username, name = (username or "").strip().lower(), " ".join((name or "").split())
    if not USERNAME_RE.match(username):
        raise ValueError("Username 3-32 karakter: huruf kecil, angka, titik, garis bawah, atau strip")
    if not 2 <= len(name) <= 60:
        raise ValueError("Nama lengkap 2-60 karakter")
    if not 6 <= len(password or "") <= 128:
        raise ValueError("Password minimal 6 karakter")
    with _lock:
        rows = users()
        if any(u["username"] == username for u in rows):
            raise ValueError("Username sudah dipakai")
        u = _new(username, name, "user", password)  # pendaftaran mandiri selalu peran user
        rows.append(u)
        _save(rows)
        return public(u)

def authenticate(username, password, now=None):
    """Kembalikan data publik pengguna atau None. PermissionError bila terlalu banyak percobaan gagal."""
    global _DUMMY
    now = now or time.time()
    key = (username or "").strip().lower()
    recent = [t for t in _fails.get(key, []) if now - t < FAIL_WINDOW]
    if len(recent) >= MAX_FAILS:
        raise PermissionError("Terlalu banyak percobaan. Coba lagi beberapa menit lagi.")
    u = get_user(key)
    _DUMMY = _DUMMY or hash_password("dummy-password")  # samakan waktu proses meski akun tidak ada
    ok = verify_password(password or "", u["pw"] if u else _DUMMY) and u is not None
    if not ok:
        _fails[key] = recent + [now]
        return None
    _fails.pop(key, None)
    return public(u)

# ---------------------------------------------------------------- token
def _secret():
    if os.getenv("SECRET_KEY"):
        return os.environ["SECRET_KEY"].encode()
    with _lock:
        if not SECRET_FILE.exists():
            _atomic_write(SECRET_FILE, secrets.token_hex(32))
        return SECRET_FILE.read_text(encoding="utf-8").strip().encode()

def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def make_token(user, now=None):
    body = _b64(json.dumps({"u": user["username"], "exp": int((now or time.time()) + TOKEN_TTL)}).encode())
    return body + "." + _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())

def verify_token(token, now=None):
    """Kembalikan data publik pengguna (peran diambil dari data terbaru) atau None."""
    try:
        body, sig = token.split(".")
        good = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        d = json.loads(_unb64(body))
        if d["exp"] < (now or time.time()):
            return None
        u = get_user(d["u"])
        return public(u) if u else None
    except (ValueError, KeyError, AttributeError, TypeError):
        return None

def list_users():
    return [{**public(u), "created": u["created"]} for u in users()]

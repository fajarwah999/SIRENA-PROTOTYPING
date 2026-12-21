import json
import xml.dom.minidom as minidom
from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.main import app
from services.covers.svg import cover_svg

BOOKS = json.loads((Path(__file__).resolve().parents[2] / "data" / "raw" / "books.json").read_text(encoding="utf-8"))
c = TestClient(app)


def test_semua_buku_punya_sampul_svg_valid():
    for b in BOOKS:
        minidom.parseString(cover_svg(b))


def test_endpoint_sampul():
    r = c.get("/api/v1/books/B-00101/cover.svg")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert "Computer Networking" in r.text


def test_sampul_buku_tidak_ada_404():
    assert c.get("/api/v1/books/B-XXXXX/cover.svg").status_code == 404


def test_judul_berbahaya_di_escape():
    svg = cover_svg({"biblio_id": "B-1", "title": '<script>alert(1)</script> "x"', "author": "A & B", "category": "Matematika"})
    assert "<script>" not in svg
    minidom.parseString(svg)


def test_cover_pakai_foto_lokal_bila_ada(tmp_path, monkeypatch):
    import apps.api.main as m
    monkeypatch.setattr(m, "COVERS_DIR", tmp_path)
    r = c.get("/api/v1/books/B-00101/cover")
    assert r.headers["content-type"].startswith("image/svg+xml")  # belum ada foto -> sampul buatan
    (tmp_path / "B-00101.jpg").write_bytes(b"\xff\xd8\xff" + b"x" * 100)
    r = c.get("/api/v1/books/B-00101/cover")
    assert r.headers["content-type"] == "image/jpeg" and r.content.startswith(b"\xff\xd8\xff")
    assert c.get("/api/v1/books/B-XXXXX/cover").status_code == 404


def test_skrip_unduh_sampul_dengan_jaringan_tiruan(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("dl", Path(__file__).resolve().parents[2] / "scripts" / "download_covers.py")
    dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)
    monkeypatch.setattr(dl, "OUT", tmp_path)
    F = dl.F
    monkeypatch.setattr(dl.time, "sleep", lambda *_: None)
    jpg = b"\xff\xd8\xff" + b"y" * 3000

    def fake(url, timeout=20):
        if "/b/isbn/9780439554930" in url or "/b/id/777" in url:
            return jpg
        if "search.json" in url:
            return b'{"docs":[{"cover_i":777}]}'
        raise OSError("404")
    monkeypatch.setattr(F, "fetch", fake)
    assert dl.work({"biblio_id": "B-1", "title": "HP", "author": "R", "isbn13": "9780439554930"}, False) == ("B-1", "ok")
    assert dl.work({"biblio_id": "B-2", "title": "Tanpa ISBN", "author": "X"}, False) == ("B-2", "ok")  # lewat pencarian judul
    assert dl.work({"biblio_id": "B-1", "title": "HP", "author": "R"}, False)[1] == "sudah ada"
    assert (tmp_path / "B-1.jpg").read_bytes() == jpg
    monkeypatch.setattr(F, "fetch", lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    assert dl.work({"biblio_id": "B-3", "title": "Z", "author": "Z"}, False)[1] == "tidak ketemu"


def test_cover_unduh_otomatis_dan_tersimpan(tmp_path, monkeypatch):
    import apps.api.main as m
    from services.covers import fetch as F
    monkeypatch.setattr(m, "COVERS_DIR", tmp_path)
    monkeypatch.setattr(F, "_MISS", {}); monkeypatch.setenv("COVERS_ONLINE", "1")
    jpg = b"\xff\xd8\xff" + b"z" * 3000
    calls = []
    def fake(url, timeout=5):
        calls.append(url)
        return b'{"docs":[{"cover_i":42}]}' if "search.json" in url else jpg
    monkeypatch.setattr(F, "fetch", fake)
    r = c.get("/api/v1/books/B-00101/cover")
    assert r.headers["content-type"] == "image/jpeg" and (tmp_path / "B-00101.jpg").exists()
    n = len(calls)
    c.get("/api/v1/books/B-00101/cover")
    assert len(calls) == n  # kedua kali dari berkas lokal, tidak unduh lagi


def test_cover_offline_tidak_memperlambat_dan_pakai_cadangan(tmp_path, monkeypatch):
    import apps.api.main as m
    from services.covers import fetch as F
    monkeypatch.setattr(m, "COVERS_DIR", tmp_path)
    monkeypatch.setattr(F, "_MISS", {}); monkeypatch.setattr(F, "_paused_until", 0.0); monkeypatch.setattr(F, "_fail_streak", 0)
    n = []
    def boom(url, timeout=5):
        n.append(url); raise OSError("offline")
    monkeypatch.setattr(F, "fetch", boom)
    r = c.get("/api/v1/books/B-00101/cover")
    assert r.headers["content-type"].startswith("image/svg+xml")
    k = len(n); c.get("/api/v1/books/B-00101/cover")
    assert len(n) == k  # gagal dicatat, tidak dicoba lagi sampai TTL lewat
    monkeypatch.setenv("COVERS_ONLINE", "0")
    assert c.get("/api/v1/books/B-00102/cover").headers["content-type"].startswith("image/svg+xml")
    assert len(n) == k

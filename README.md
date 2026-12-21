# SIRENA – Sistem Intelligent Referensi dan Asistensi

Prototipe agen cerdas perpustakaan digital (retrieval + tool read-only + Verifier + guardrail).
Struktur direktori mengikuti proposal SIRENA (Bab 4 dan 5).

## Menjalankan (Windows PowerShell, dari folder ini)
```
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn apps.api.main:app --reload
```
Buka http://localhost:8000 (web) atau http://localhost:8000/docs (API).

## Halaman web
- **Beranda**: statistik koleksi, jelajah kategori, koleksi terbaru, jam layanan, dan cara kerja.
- **Katalog**: telusuri 350 buku (17 kategori) dengan filter kata kunci, kategori, status, dan paginasi.
- **Tanya SIRENA**: chat agen dengan kartu buku terverifikasi.
- **Request Buku**: ajukan buku yang belum ada, dukung (+1) request teman. Judul yang sudah ada di katalog ditolak otomatis, judul kembar hanya menambah dukungan.

Perintah `uvicorn` harus dijalankan dari folder utama (yang berisi `apps` dan `services`).

## Menjalankan tes
```
pytest
```

## Endpoint baru (v0.3)
`GET /api/v1/books` (filter `category`, `status`, `q`, `sort=terbaru`, `page`, `per_page`), `GET /api/v1/books/categories`, `GET /api/v1/stats`, `GET /api/v1/faq`, `GET/POST /api/v1/requests`, `POST /api/v1/requests/{id}/vote`.

## Peta folder
- `apps/web`       UI chat (index.html)
- `apps/api`       API FastAPI (Tabel 5.8)
- `services/*`     agent, rag, tools (read-only), verifier, policy, requests (request buku)
- `data/raw`       katalog contoh, FAQ, leksikon sinonim (JSON)
- `tests`          uji unit

## Yang baru di v0.4
**Dataset 350 buku.** 66 buku inti (informatika, `data/raw/books_core.json`) + 284 buku dari dataset Kaggle
*goodbooks-10k* (novel, sains populer, sejarah, psikologi, bisnis, dst.). Dibuat ulang dengan:
```
python scripts/build_dataset.py --src folder/csv-kaggle     # books.csv, tags.csv, book_tags.csv
python scripts/build_dataset.py --download                  # atau unduh dari mirror GitHub
```
Judul, penulis, tahun, rating, ISBN, dan tag adalah data asli. Abstrak disusun otomatis dari tag, sedangkan nomor panggil,
rak, dan status pinjam **fiktif** (seed tetap). Tinjau lisensi dataset sebelum dipakai di luar tugas/prototipe.

**Agen lebih mirip AI sungguhan.**
- Pencarian BM25 per-field + sinonim Indonesia-Inggris + toleransi salah ketik ("jaringn komputr" tetap ketemu).
- Paham kalimat natural: "novel fantasi populer yang tersedia", "mirip Harry Potter", "ceritakan tentang Dune".
- Memori percakapan per sesi: "yang kedua masih tersedia?", "tampilkan yang lain", "cari yang mirip itu".
- Jawaban berbahasa alami + chip saran lanjutan; semua fakta (status, rak, nomor panggil) tetap dari katalog.
- **Lapisan LLM opsional**: isi `LLM_PROVIDER` dan `LLM_API_KEY` di `.env` (Anthropic atau API kompatibel OpenAI).
  LLM hanya memilih dari kandidat hasil retrieval; buku yang dipilihnya diperiksa Verifier, diulang bila ada ID palsu,
  dan bila tetap salah, jawabannya diganti jawaban lokal. Tanpa API key, semuanya berjalan lokal tanpa LLM.

Mengaktifkan LLM (PowerShell):
```
$env:LLM_PROVIDER="anthropic"; $env:LLM_API_KEY="sk-ant-..."; uvicorn apps.api.main:app --reload
```
Cek mode aktif di `GET /api/v1/health`. Endpoint baru: `GET /api/v1/books/{id}/similar`, `DELETE /api/v1/chat/{session_id}`,
`sort=populer|rating|tahun` pada `/api/v1/books`.

Catatan: memori sesi tersimpan di RAM (hilang saat server restart). Jalur LLM sudah diuji dengan respons tiruan, belum dengan API sungguhan.

## Yang baru di v0.6: login admin/user, peminjaman, dan analitik pencarian
**Halaman login** (tombol kuning "Masuk" di header). Satu form untuk semua: sistem mengenali peran dari akunnya (admin langsung ke Dashboard, pengunjung ke Beranda). Tab **Daftar** hanya membuat akun pengunjung. Ada dua peran:

| Peran | Cara dapat akun | Bisa apa |
|---|---|---|
| **Pengunjung** | Daftar sendiri di halaman login | Cari buku, tanya SIRENA, ajukan peminjaman, lihat dan batalkan peminjamannya sendiri |
| **Admin** | Dibuat sistem saat pertama jalan | Semua di atas, plus menu **Peminjaman** (semua pengguna) dan **Dashboard** |

Akun awal (ganti sebelum dipakai di luar demo, lihat `.env.example`):
`admin` / `admin123` dan `pengunjung` / `pengunjung123`.

**Peminjaman dengan jam/hari.** Buka detail buku, pilih durasi (1-168 jam atau 1-7 hari), lalu *Ajukan peminjaman*.
Alurnya: `menunggu` -> admin *Setujui* (jam mulai berjalan, buku jadi *dipinjam*) -> admin *Tandai kembali*.
Aturan mengikuti FAQ: maksimal 3 peminjaman aktif per orang, durasi maksimal 7 hari, denda Rp1.000 per hari terlambat.
Menu **Peminjaman** menampilkan jatuh tempo, sisa waktu, dan status terlambat. User hanya melihat miliknya; admin melihat semua
dan memproses pengajuan. Status buku di katalog dan di jawaban chat ikut berubah.

**Dashboard admin.** Peringkat *buku paling dicari* (dilihat dan muncul di hasil pencarian), *kata kunci paling dicari*,
*riwayat pencarian terbaru* beserta nama penggunanya, ringkasan peminjaman, dan daftar pengguna. Bisa disaring 7 atau 30 hari.
Riwayat akun juga tersedia di `GET /api/v1/me/history`.

**Peringkat untuk semua pengguna.** Menu **Peringkat** (terbuka untuk pengunjung, bahkan tamu, tanpa login) memuat dua tab:
*Paling dicari* (dari buku yang dibuka dan muncul di hasil pencarian, bisa disaring 7/30 hari atau semua waktu, plus kata kunci
paling dicari) dan *Paling populer* (jumlah penilaian pembaca Goodreads, bisa disaring per kategori). Hanya angka agregat yang
tampil, tanpa nama atau ID pengguna; rincian per pengguna tetap khusus admin di Dashboard. Kedua rak juga muncul di Beranda.
Peringkat "paling dicari" terisi dari pemakaian nyata, jadi kosong di instalasi baru. Untuk demo, isi data **contoh**
(pengguna `demo-user-01..12`, bukan aktivitas asli) dengan `python scripts/seed_demo_activity.py`, dan hapus dengan `--clear`.

**Agen chat tetap hanya membaca katalog.** Bila diminta meminjam lewat chat, SIRENA mengarahkan ke menu Peminjaman.

Endpoint baru: `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `GET|POST /loans`, `POST /loans/{id}/approve|reject|return|cancel`,
`GET /loans/rules`, `GET /admin/analytics`, `GET /admin/users`, `GET /me/history` (semua di bawah `/api/v1`).

Keamanan prototipe: password disimpan sebagai hash scrypt + salt, token bertanda tangan HMAC berlaku 8 jam, login dibatasi
5 kegagalan per 5 menit, endpoint admin menolak user biasa (403) dan tamu (401). Keterbatasan: data disimpan di berkas JSON
(`data/processed/`), token disimpan di `localStorage` browser, belum ada HTTPS bawaan, reset password, atau perpanjangan peminjaman.
Untuk produksi gunakan basis data, HTTPS, dan SSO kampus.

> **Asal data?** Lihat [docs/DATASET.md](docs/DATASET.md) (sumber, lisensi CC BY-SA 4.0, mana yang asli dan mana yang simulasi) atau tombol "Sumber data" di aplikasi.

## Yang baru di v0.5: populer, sedang dicari, riwayat pengguna
Beranda sekarang punya rak **Rekomendasi untukmu**, **Sedang populer**, **Sedang dicari** (plus chip topik), dan **Terakhir kamu lihat**.
- *Sedang populer*: urut jumlah penilaian pembaca di dataset Kaggle (hanya buku yang punya data rating).
- *Sedang dicari*: dihitung dari aktivitas nyata 7 hari terakhir (buku dilihat = 3 poin, muncul di jawaban chat = 1 poin).
  Bila aktivitas belum cukup, sisanya diisi buku populer dan UI menyebutnya terus terang.
- *Rekomendasi untukmu*: dari buku yang kamu buka dan topik yang kamu cari (kemiripan TF-IDF), tanpa buku yang sudah dilihat.
- **Riwayat pengguna** memakai ID acak anonim yang dibuat browser (`localStorage`), tanpa login. Yang disimpan di server hanya ID buku
  yang dilihat dan *kata kunci topik* pencarian (maks. 5.000 kejadian, `data/processed/activity.json`). Hapus lewat panel Riwayat
  atau `DELETE /api/v1/users/{id}/history`. Ganti browser = ID baru = riwayat baru; untuk riwayat lintas perangkat perlu login.
- Env `TRENDING_MIN_USERS` (default 1): naikkan (mis. 3) agar topik baru tampil di "sedang dicari" bila dicari minimal sekian pengguna berbeda.

Endpoint: `GET /api/v1/popular`, `GET /api/v1/trending`, `POST /api/v1/activity`, `GET|DELETE /api/v1/users/{id}/history`,
`GET /api/v1/users/{id}/recommendations`. Bila disimpan di server publik, tambahkan pemberitahuan privasi dan autentikasi.

## Prinsip
- Hanya membaca katalog (read-only), tidak melakukan peminjaman (RB-05).
- Setiap buku pada jawaban harus lolos Verifier (RB-01, RB-02).
- Request buku disimpan terpisah di `data/processed/requests.json` dan tidak pernah mengubah katalog.
- Data katalog dan pedoman adalah contoh; nomor panggil dan rak fiktif.

## Yang baru di v0.7: login satu halaman dan sampul buku
- **Login satu form.** Tidak ada lagi tab Mahasiswa/Admin; peran dibaca dari akun. Akun demo mahasiswa diganti menjadi `pengunjung` / `pengunjung123`
  (bila `data/processed/users.json` sudah ada dari versi lama, akun `mahasiswa` lama tetap berlaku sampai file itu dihapus).
- **Gambar sampul di setiap buku.** Setiap buku punya gambar sampul buatan sistem (ilustrasi per kategori + judul + penulis), disajikan lewat
  `GET /api/v1/books/{id}/cover.svg` (kode di `services/covers/svg.py`), jadi selalu tampil tanpa internet. Bila browser online, sampul asli dari
  Open Library ditampilkan di atasnya: pertama lewat ISBN, lalu pencarian judul+penulis (disimpan di `localStorage`); kalau tidak ketemu, sampul buatan tetap dipakai.

**Foto sampul asli: otomatis.** Selama komputer yang menjalankan aplikasi terhubung internet, server mengunduh foto sampul dari Open Library
saat sebuah buku pertama kali ditampilkan, lalu menyimpannya di `data/covers/<biblio_id>.jpg` (kunjungan berikutnya instan dan tanpa internet).
Urutan: ISBN, lalu pencarian judul+penulis. Buku yang tidak ketemu atau saat offline memakai sampul buatan, dan server berhenti mencoba sementara
supaya halaman tidak lambat. Matikan dengan env `COVERS_ONLINE=0`. Ingin mengunduh semuanya sekaligus (mis. sebelum presentasi tanpa internet):
```
python scripts/download_covers.py          # tambah --force untuk mengunduh ulang
```

## Logo
Logo huruf S ada di `apps/web/logo.svg` (disajikan di `/logo.svg`, dipakai juga sebagai ikon tab browser). Untuk mengganti logo, timpa berkas itu.

# Kartu Data SIRENA: asal-usul dan batasan

Dokumen ini menjawab pertanyaan "datanya dari mana?". Diverifikasi 23 November 2026.

## 1. Ringkasan
Katalog prototipe berisi **350 judul** dalam 17 kategori:

| Bagian | Jumlah | Asal |
|---|---|---|
| Katalog inti informatika | 66 | Katalog contoh bawaan proyek SIRENA (`data/raw/books_core.json`). **Bukan dari Kaggle.** Tim penyusun yang menjelaskan sumber rincinya. |
| Dataset Kaggle goodbooks-10k | 284 | Disaring dari dataset publik di bawah ini (`scripts/build_dataset.py`). |

## 2. Sumber dataset Kaggle
- **Nama:** goodbooks-10k
- **Pembuat:** Zygmunt Zajac (dirilis 2017)
- **Kaggle:** https://www.kaggle.com/datasets/zygmunt/goodbooks-10k
- **GitHub (sumber yang kami unduh):** https://github.com/zygmuntz/goodbooks-10k (isi sama dengan Kaggle)
- **Asal data aslinya:** metadata buku diekstrak dari Goodreads (README: "extracted from goodreads XML files").
- **Lisensi:** Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0), tertulis di berkas `LICENSE` repositori.
  Artinya boleh dipakai dan diolah dengan **menyebut sumber**, dan hasil turunan yang disebarkan memakai lisensi yang sama.
- **Berkas yang dipakai:** `books.csv`, `tags.csv`, `book_tags.csv`.
- **Sitasi yang dianjurkan pembuatnya:** Z. Zajac, "Goodbooks-10k: a new dataset for book recommendations," FastML, 2017. http://fastml.com/goodbooks-10k
- Catatan: server pengembangan tidak dapat membuka kaggle.com, sehingga berkas diunduh dari mirror GitHub milik pembuat yang sama.
  Anda dapat mengulang dengan unduhan Kaggle: `python scripts/build_dataset.py --src folder-csv-kaggle`.

## 3. Cara memilih 284 judul dari 10.000
Urutan penyaringan (deterministik, bisa diulang):
1. Bahasa Inggris (`language_code` diawali `en`), rating rata-rata minimal 3,8, tahun terbit tersedia.
2. Kategori ditentukan dari **tag pembaca** (misal fantasy, history, psychology) memakai pemetaan buatan tim.
3. Diurutkan dari jumlah penilaian terbanyak; satu buku per seri; maksimal dua buku per penulis.
4. Kuota per kategori: Sastra Klasik 45, Fantasi & Fiksi Ilmiah 55, Misteri & Thriller 40, Fiksi Populer & Remaja 45,
   Sejarah & Biografi 30, Sains Populer 22, Psikologi & Pengembangan Diri 22, Filsafat & Sosial 15, Manajemen & Bisnis 10.

## 4. Mana yang data asli, mana yang simulasi
| Kolom | Status | Keterangan |
|---|---|---|
| `title`, `author` | Asli | Dari `books.csv`. Akhiran seri "(Seri, #1)" dibuang; penulis dibatasi dua nama pertama. |
| `year`, `rating`, `ratings_count`, `isbn13` | Asli | Dari `books.csv` (`original_publication_year`, `average_rating`, `ratings_count`, `isbn13`). |
| `goodbooks_book_id`, `goodreads_book_id`, `source_url` | Asli | Penanda untuk menelusuri baris ke dataset dan ke halaman Goodreads. |
| `subject` | Asli, diolah | Tag teratas dari `book_tags.csv` setelah tag "sampah" (to-read, favorites, dst.) dibuang. |
| `category` | Turunan | Hasil pemetaan tag oleh tim, **bukan** klasifikasi resmi. |
| `abstract` | **Dibuat otomatis** | Disusun dari tag, penulis, dan tahun. **Bukan sinopsis asli.** |
| `call_number`, `location`, `status` | **Simulasi** | Nomor panggil gaya Dewey, rak, dan status pinjam acak (seed 2026). Bukan koleksi perpustakaan nyata. |

## 5. Cara membuktikan datanya (untuk ditunjukkan saat ditanya)
1. Buka detail buku di SIRENA, klik tautan **Goodreads**, atau lihat kolom `source_url` di CSV.
2. Unduh `books.csv` dari Kaggle, cari `book_id` = nilai `goodbooks_book_id`.
3. Contoh: B-02035 *Siddhartha* → `goodbooks_book_id` 180, `goodreads_book_id` 52036; di `books.csv`
   baris itu berisi Hermann Hesse, 1922, rating 3,99, 372.099 penilaian.
4. Seluruh 284 baris sudah dicocokkan otomatis dengan `books.csv`: tahun, rating, jumlah penilaian, dan ID Goodreads cocok semua.
   Pengujian: `tests/unit/test_dataset.py`.

## 6. Keterbatasan yang perlu disebut
- Dataset ini berisi **buku populer di Goodreads**, bukan koleksi perpustakaan kampus. Cocok untuk prototipe, bukan data layanan nyata.
- Rating dan popularitas mencerminkan pembaca Goodreads (2017), bukan mahasiswa kampus.
- Rata-rata rating dan jumlah penilaian adalah angka saat dataset diambil dan tidak diperbarui.
- Kategori, abstrak, nomor panggil, rak, dan status buatan sistem harus diganti dengan data katalog/OPAC asli pada tahap produksi.
- Lisensi CC BY-SA 4.0 mewajibkan atribusi bila katalog ini disebarkan.

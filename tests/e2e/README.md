Uji UI otomatis (browser tiruan jsdom, opsional). Butuh Node.js.

    npm install jsdom
    # terminal 1 (data bersih): hapus data/processed/*.json lalu
    uvicorn apps.api.main:app --port 8770
    # terminal 2
    node tests/e2e/login_loans.e2e.js      # login admin/pengunjung, peminjaman, persetujuan admin
    node tests/e2e/ranking.e2e.js          # halaman Peringkat (mengisi lalu menghapus data contoh)

Ini simulasi browser, bukan Firefox/Chrome sungguhan: tetap cek tampilan dengan mata.

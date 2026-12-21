# services/requests

Penyimpanan permintaan (request) buku dari mahasiswa. Disimpan terpisah di `data/processed/requests.json`,
tidak pernah menulis ke katalog (RB-05 tetap terjaga). Judul yang sudah ada di katalog ditolak, judul yang sudah
pernah diminta hanya menambah dukungan (+1).

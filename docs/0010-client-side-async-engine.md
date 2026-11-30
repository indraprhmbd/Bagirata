# 0010 - Mesin Asinkronus Sisi Klien (Pure Client-Side Async Engine)

- Status: accepted
- Tanggal: 2026-11-30
- Penulis: Tim Proyek Akhir Sistem Operasi

## Konteks

Pada implementasi awal demo interaktif (`docs/0007-demo-interaktif.md`), alur pengiriman beban audiens dilakukan melalui injektor sisi server (*server-side batch injector* di `server.py` dan `generator.py`). Ketika audiens menekan tombol "Kirim", peramban mengirim perintah POST ke `demo.go4.my.id`, kemudian sebuah thread tunggal di server Python melakukan *looping* koneksi HTTP ke `127.0.0.1:8080`.

Model ini memiliki keterbatasan mendasar:
1. **Bottleneck Konkurensi**: Jika 30 siswa di kelas menekan tombol "Kirim" bersamaan, server menolak permintaan berikutnya dengan status 429 ("job lain sedang berjalan") karena antrean job dibatasi satu pekerjaan aktif.
2. **Kunci Global Antarmuka**: Antarmuka web audiens menonaktifkan tombol kirim secara global setiap kali ada beban yang sedang berjalan di kluster, sehingga siswa lain tidak bisa berpartisipasi serentak.
3. **Simulasi Sintetis**: Beban berasal dari soket loopback localhost VPS (`127.0.0.1`), bukan dari soket jaringan riil masing-masing ponsel audiens. Hal ini tidak mencerminkan karakteristik penanganan banyak soket konkuren (*multiplexing epoll*) di tingkat kernel sistem operasi.

## Opsi yang Dipertimbangkan

1. **Opsi A: Aggregator Antrean Sisi Server (Multi-Worker Queue)**
   - Menambah worker thread injektor di `server.py` menjadi 30 thread independen dan menampung semua kiriman audiens ke dalam antrean bersama (*priority queue*).
   - *Kelemahan*: Beban tetap dibangkitkan dari localhost VPS, beban memori Python di VPS bertambah, dan latensi yang diukur adalah latensi internal server, bukan latensi jaringan riil audiens.

2. **Opsi B: Mesin Asinkronus Murni Sisi Klien (Pure Client-Side Async Multiplexing Engine) - DIPILIH**
   - Peramban ponsel masing-masing siswa mengeksekusi permintaan HTTP `fetch()` secara asinkronus langsung ke titik masuk kluster (`https://os.go4.my.id/`).
   - Kernel Linux dan HAProxy menangani koneksi konkuren dari puluhan IP dan port sumber yang berbeda secara simultan menggunakan *system call* `epoll`.
   - Panel presenter (`kendali.go4.my.id`) tetap mempertahankan injektor beban tinggi sisi server (10.000 sampai 50.000 request) untuk demonstrasi uji kapasitas ekstrem dan *failover*.

## Keputusan Arsitektur

Memilih **Opsi B** dengan rincian implementasi:

### 1. Cross-Origin Resource Sharing (CORS) pada Titik Masuk Kluster
Karena halaman audiens berada di `https://demo.go4.my.id/` dan request ditembakkan langsung ke `https://os.go4.my.id/`, HAProxy dikonfigurasi untuk menambahkan header CORS pada setiap respons HTTP:
```haproxy
frontend fe_cluster
    bind :8080
    http-response set-header Access-Control-Allow-Origin "*"
    http-response set-header Access-Control-Allow-Methods "GET, OPTIONS"
    http-response set-header Access-Control-Allow-Headers "Content-Type"
```

### 2. Pipeline Konkurensi Sisi Klien (Sliding Window)
Di dalam `app.js`, pengiriman beban dieksekusi menggunakan *Promise pool* dengan konkurensi terkendali (*sliding window*):
- Mengirimkan request berurutan sesuai laju yang dipilih audiens (*rate pacing*).
- Membatasi koneksi bersamaan (*in-flight*) maksimal 12 koneksi per ponsel guna mencegah saturasi soket peramban *mobile*.
- Pengguna dapat menghentikan pengiriman kapan saja menggunakan `AbortController`.

### 3. Kontrol Laju Terstandarisasi (Option Pills)
Input angka manual digantikan dengan tombol pilihan cepat (*option pills*) yang ramah layar sentuh ponsel:
- **50 /s** (Santai - uji aliran lambat)
- **100 /s** (Sedang - default seimbang)
- **200 /s** (Cepat - respons agresif)
- **400 /s** (Maksimal - stress peramban)

Preset jumlah request tetap dipertahankan: **10 request**, **100 request**, dan **1.000 request**.

### 4. Perhitungan Latensi dan Statistik Pribadi (Personal Tally)
Setiap ponsel siswa mengukur dan menampilkan:
- **Latensi Riil (RTT End-to-End)**: Dihitung menggunakan `performance.now()` per request (p50 dan p95 riil jaringan audiens).
- **Distribusi Server Pribadi**: Menghitung respons teks (`worker1`, `worker2`, `worker3`) secara langsung di antarmuka ponsel siswa. Siswa dapat membuktikan bahwa request mereka dibagi rata oleh load balancer secara personal.
- **Transparansi Error**: Membedakan respons HTTP 503 (server mati) dan error jaringan (*aborted* / *network drop*).

## Konsekuensi

### Positif
1. **Konkurensi Tanpa Batas**: 30 sampai 50 mahasiswa di kelas dapat menekan tombol "Kirim" secara serentak tanpa saling mengunci atau menerima status 429.
2. **Realisme Sistem Operasi**: HAProxy dan kernel Linux host menerima puluhan soket TCP independen dari berbagai klien riil, mendemonstrasikan efisiensi event loop non-blocking `epoll` di Linux.
3. **Penyebaran Beban Komputasi**: Beban pengiriman loop dialihkan dari CPU VPS ke masing-masing prosesor ponsel siswa, menjaga VPS tetap dingin dan stabil.
4. **Metrik Riil**: Siswa dapat membandingkan latensi koneksi internet mereka sendiri langsung di ponsel.

### Mitigasi
- Untuk mencegah penolakan kuota oleh Cloudflare pada domain publik, batas maksimal pengiriman per sesi tombol dibatasi 1.000 request per siswa.
- Jika presenter ingin mendemonstrasikan beban 10.000 sampai 50.000 request untuk menguji *CPU throttling* cgroups v2, presenter melakukannya dari panel `kendali.go4.my.id` yang memanfaatkan injektor lokal berkecepatan tinggi.

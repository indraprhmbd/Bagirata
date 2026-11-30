# 0008 - Tema Tampilan Proyektor dan Ketahanan Simulasi Beban

- Tanggal: 30 Nov 2026
- Status: accepted
- Tujuan: memperbaiki batas waktu generator beban (mencegah timeout dini pada 50.000 req), transparansi penghitungan request gagal (client vs HAProxy), dan penambahan mode terang (Light Mode ramah proyektor) di seluruh web UI.

## 1. Masalah yang Diidentifikasi

### 1.1 Timeout Dini pada 50.000 Request
- **Gejala**: Pengguna mengirim 50.000 request dengan laju 500 req/s, tetapi berhenti di ~30.000 request dengan status `timeout`.
- **Akar Masalah**: Pada `generator.py`, jika `job.duration` tidak diisi (hanya `count`), generator memakai `DEFAULT_DEADLINE = 60.0` detik. Pada laju 500 req/s, 50.000 request secara matematis membutuhkan minimal $50.000 / 500 = 100$ detik. Apalagi jika ada simulasi failover di tengah jalan (koneksi ke node mati butuh waktu retry TCP ~1-3 detik), waktu total membengkak sehingga terpotong di detik ke-60 (~30.000 request).
- **Solusi**: Deadline dinamis berbasis formula:
  $$\text{Deadline} = \text{start} + \max\left(\frac{\text{count}}{\text{pace}} \times 2.0 + 30, \; 180\right)$$
  Jika `duration` disetel eksplisit, deadline adalah $\text{start} + \text{duration} + 10$ detik grace period.

### 1.2 Transparansi Request Gagal (Discrepancy 20 vs 10)
- **Gejala**: Generator mencatat 20 gagal, tetapi dashboard hanya menampilkan 10 gagal.
- **Akar Masalah**:
  1. HAProxy mencatat 10 request error 503 (`hrsp_5xx`).
  2. Generator client di Python memakai `worker_timeout = 5.0` detik. Saat node dibekukan, HAProxy mencoba retry 3 kali. Sebagian koneksi di sisi client melebihi 5.0 detik dan diputus oleh Python client (`socket.timeout`), padahal HAProxy masih memproses atau me-redispatch.
  3. Dashboard hanya membaca metrik internal HAProxy CSV (`hrsp_5xx` dan connection error backend), bukan metrik dari sudut pandang client.
- **Solusi**:
  1. Naikkan `worker_timeout` di generator ke 10.0 detik agar sinkron dengan siklus retry HAProxy (`inter 1s, fall 2, retries 3`).
  2. Simpan rincian kegagalan di objek job: `errors_detail` memecah kegagalan menjadi:
     - `http_5xx`: respon error dari load balancer.
     - `timeout`: koneksi client melebihi batas waktu.
     - `conn_err`: koneksi ditolak/reset.
  3. Tampilkan metrik kegagalan secara transparan di UI audiens, panel presenter, dan sinkronkan pembacaan di dashboard.

### 1.3 Mode Tampilan Proyektor (Light Mode)
- **Kebutuhan**: Layar proyektor ruangan kelas sering kali buram atau tidak kontras jika memakai tema gelap murni (Dark Mode). Diperlukan mode terang (Light Mode) yang nyaman di mata dan mudah dibaca audiens dari baris belakang.
- **Aturan Warna**:
  - **Bukan putih murni** (`#ffffff` dilarang untuk latar utama karena menyilaukan dan merusak kontras proyektor).
  - Latar utama: `#f6f8fa` (warm off-white/paper).
  - Kartu/Panel: `#ffffff` dengan border tegas 1 px `#d0d7de`.
  - Teks utama: `#1f2328` (charcoal kontras tinggi).
  - Teks sekunder/muted: `#636c76`.
  - Status HIDUP: `#1a7f37` (forest green WCAG AA).
  - Status MATI: `#cf222e` (crimson).
  - Status TERTUNDA: `#9a6700` (amber).
  - Aksen / Jalur request: `#0969da` (deep blue).
- **Penerapan Konsisten**:
  - Diterapkan seragam di 3 web UI:
    1. `dash.go4.my.id` (Dashboard proyektor)
    2. `demo.go4.my.id` (Aplikasi audiens)
    3. `kendali.go4.my.id` (Panel kendali presenter)
  - Tombol toggle tema di header: `[ Mode: Terang / Gelap ]`.
  - Disimpan di `localStorage.getItem("os_cluster_theme")`.
  - Script pencegah flash layar putih diletakkan langsung di bagian atas dokumen.

---

## 2. Rencana Implementasi

| Komponen | File | Tindakan |
| :--- | :--- | :--- |
| Generator | `os-cluster/demo/generator.py` | Deadline adaptif ($count/pace \times 2 + 30$), worker timeout 10.0s, pencatatan `errors_detail`. |
| Server Demo | `os-cluster/demo/server.py` | Validasi batas waktu hingga 300s, expose rincian error di `/api/state` dan audit log. |
| Dashboard Server | `os-cluster/dashboard/server.py` | Tambah pembacaan error frontend + backend secara komprehensif. |
| CSS Dashboard | `os-cluster/dashboard/index.html` | Tambah token CSS `[data-theme="light"]`, tombol switch tema, adaptasi warna SVG. |
| CSS Demo | `os-cluster/demo/static/style.css` | Tambah token CSS `[data-theme="light"]` dan penyesuaian kontras form/tombol. |
| JS UI | `os-cluster/dashboard/index.html`, `demo/static/app.js`, `presenter.js` | Logika toggle tema + persistensi `localStorage`. |

---

## 3. Verifikasi
1. Uji burst 50.000 req / 500 rps sambil pause server di tengah jalan -> dipastikan tidak timeout prematur, selesai penuh atau sampai batas waktu yang wajar.
2. Rincian error diverifikasi: jika ada request gagal, jumlah dan penyebab (5xx vs timeout) dicatat transparan.
3. Uji visual tombol tema di ketiga halaman, pastikan semua elemen, SVG, grafik, dan teks kontras tinggi di layar.

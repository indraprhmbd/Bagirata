# 0005 - Dashboard Visual dan Skenario Demo

- Tanggal: 30 Nov 2026
- Status: active
- Tujuan: menjelaskan kluster ke audiens awam tanpa tabel metrik
- Alamat: `http://127.0.0.1:8090` di host, diakses lewat tunnel

## 1. Masalah

Halaman stats bawaan HAProxy akurat tetapi tidak bisa dibaca mahasiswa awam. Isinya
tabel `pxname`, `stot`, `ereq`. Endpoint layanan di port 8080 hanya mengembalikan teks
`node-11`. Keduanya bagus untuk bukti, buruk untuk pemahaman.

Audiens awam hanya menangkap tiga hal: sesuatu yang bergerak, sesuatu yang berubah warna,
dan satu angka besar.

## 2. Apa yang ditampilkan

| Bagian | Isi | Pesan |
| :--- | :--- | :--- |
| Angka besar | total request, request per detik, request gagal, server hidup | "sistem melayani ribuan request tanpa satu pun gagal" |
| Alur | Pengguna, Pintu masuk, tiga Server, titik request beranimasi | "satu pintu membagi tugas ke tiga server" |
| Kartu server | LED status, jumlah request, bar CPU dan RAM | "server hidup hijau, mati merah, batas CPU dan RAM terlihat" |
| Riwayat kejadian | waktu dan teks transisi status | "failover adalah peristiwa, bukan angka" |
| Keterangan bawah | legenda bahasa manusia | audiens tidak perlu bertanya arti warna |

## 3. Sumber data

| Yang tampil | Sumber | Catatan |
| :--- | :--- | :--- |
| Status UP/DOWN | CSV stats HAProxy di `127.0.0.1:8404/;csv` | sama dengan yang dipakai HAProxy untuk routing |
| Jumlah request per server | kolom `stot` pada CSV | selisih antar sampel menjadi request per detik |
| Request gagal | `ereq + econ + eresp` pada baris backend | nol saat uji failover |
| CPU | `cpu.stat` (`usage_usec`) di cgroup container | akurat, tidak memakai `podman stats` yang tidak konsisten |
| RAM | `memory.current` di cgroup container | batas diambil dari `memory.max` |
| Batas CPU | `HostConfig.NanoCpus` lewat `podman inspect` | 0,5 core = 500000000 |

Semua pengambilan data read-only. Dashboard tidak punya tombol yang bisa merusak.

## 4. Kenapa bukan Grafana atau Prometheus

| Opsi | Alasan tidak dipakai |
| :--- | :--- |
| Grafana + Prometheus + exporter | tiga layanan baru, RAM ratusan MB, konfigurasi rawan di 2 vCPU |
| Halaman stats HAProxy saja | akurat, tetapi tidak accessible untuk awam |
| Video animasi statis | tidak meyakinkan saat tanya jawab |
| Dashboard Python stdlib | satu proses, sekitar 25 MB, offline, bisa dibuat sesuai cerita |

Python dipakai karena sudah ada di host. Go lebih ringan saat runtime tetapi butuh
toolchain dan langkah build tambahan. Selisih 15 MB tidak berarti di sisa 1,1 GB.

## 5. Cara menjalankan

Sudah terpasang sebagai unit systemd `os-dashboard.service`.

```bash
sudo systemctl status os-dashboard
sudo systemctl restart os-dashboard
sudo journalctl -u os-dashboard -n 20 --no-pager
```

Akses dari laptop:

```powershell
ssh -N -L 18090:127.0.0.1:8090 <user>@<vps-host>
```

Buka `http://127.0.0.1:18090/`.

## 5.1 Tipografi dan keterbacaan

Versi pertama memakai font sistem dan istilah teknis. Dua masalah muncul saat diuji dengan
penonton awam: teks terlalu kecil karena gambar alur diperkecil, dan label seperti
`roundrobin`, `retries 3`, alamat IP, serta `cgroup v2` tidak berarti apa pun bagi mereka.

Perbaikan yang dipakai:

| Aspek | Sebelum | Sesudah |
| :--- | :--- | :--- |
| Font | font sistem bawaan | Fira Sans 400/500/600 untuk teks, Fira Code untuk angka |
| Ukuran dasar | 14 px | 16 px |
| Angka besar | 30 px | 44 px |
| Teks di dalam gambar | 11-13 px, diperkecil lagi | 15-22 px, tampil sekitar 15-21 px |
| Istilah | `roundrobin`, `retries 3`, `redispatch` | "bergiliran ke server", "gagal, pindah server" |
| Alamat IP | tampil di kartu | dihapus dari kartu, tetap ada di dokumen |
| Status | `UP` dan `DOWN` | `HIDUP` dan `MATI` |
| Panel kanan | tanpa bingkai | bingkai sejajar dengan panggung |

Font disimpan di `dashboard/fonts/` sebagai `woff2` dan disajikan oleh server Python.
Tidak ada permintaan ke Google Fonts saat demo, sehingga dashboard tetap utuh tanpa internet.

Keterbacaan dan aksesibilitas:

1. Setiap status punya kata, bukan hanya warna, jadi tetap terbaca oleh buta warna.
2. Angka memakai `Fira Code` dengan `font-variant-numeric: tabular-nums` agar tidak bergeser.
3. `prefers-reduced-motion` mematikan animasi titik dan transisi.
4. Panel riwayat memakai `aria-live="polite"`, peringatan data basi memakai `role="alert"`.
5. Tidak ada gradien, bayangan, sudut membulat berlebihan, atau ikon emoji.

## 6. Skenario demo, urut

### Adegan 1 - pembagian beban
Jalankan beban, tunjukkan total request naik, tiga kartu server dengan porsi sekitar 33%.
Kalimat: "satu pintu, tiga server, beban terbagi rata."

### Adegan 2 - kontras tanpa penyeimbang
`curl 10.89.0.12` langsung gagal saat worker2 dipause, tetapi `curl 127.0.0.1:8080`
tetap 200. Kalimat: "pengguna tidak tahu ada server yang mati."

### Adegan 3 - failover
Pause satu worker. LED jadi merah, kartu berubah gelap, porsi server lain naik ke 50%,
riwayat kejadian mencatat waktu DOWN. Angka request gagal tetap 0.

### Adegan 4 - batas kernel
Jalankan `stress-ng` di satu worker. Bar CPU naik sampai mendekati ujung, lalu berhenti
di sana karena kuota 0,5 core. Kalimat: "yang menahan adalah kernel lewat cgroup, bukan
aplikasi."

### Adegan 5 - pulih
`podman unpause`. LED hijau kembali, porsi seimbang lagi, kejadian UP tercatat.

## 7. Bukti

- `evidence/T5-dashboard/dashboard-load.png`: beban berjalan, tiga server UP, 0 gagal.
- `evidence/T5-dashboard/dashboard-failover.png`: Server 2 DOWN merah, 0 gagal, 2 dari 3 hidup.
- `evidence/T5-dashboard/haproxy-stats.png`: stats asli sebagai pembanding teknis.

## 8. Batasan

1. Read-only, tidak ada kontrol dari browser. Perusakan dilakukan dari terminal agar
   narasi demo tetap terkendali.
2. Angka RAM kecil karena container hanya menjalankan httpd statis.
3. Butuh `sudo` untuk membaca cgroup container rootful, sehingga unit berjalan sebagai root.
4. Hanya untuk satu host. Kalau nanti node tersebar, sumber data harus diganti ke exporter.
5. Porsi pada kartu dihitung dari total request kumulatif, bukan dari laju sesaat, supaya
   angkanya tidak berubah menjadi nol ketika beban berhenti.
6. Mematikan server saat trafik keep-alive sedang berjalan memunculkan 13 request gagal
   dari 207.209 request, sekitar 0,006 persen. Tanpa keep-alive, jumlah gagal tetap nol.
   Penyebabnya koneksi yang sudah terbuka ke server yang dibekukan, bukan kesalahan
   pembagi beban. Untuk demo dipakai `ab` tanpa `-k`.

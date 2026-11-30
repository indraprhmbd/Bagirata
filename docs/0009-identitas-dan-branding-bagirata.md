# 0009 - Identitas Proyek: Bagirata

- Status: accepted
- Tanggal: 2026-11-30
- Penulis: Tim Proyek Akhir Sistem Operasi

## Konteks

Proyek akhir ini sebelumnya dirujuk secara umum sebagai "mini kluster" atau "os-cluster". Untuk keperluan presentasi di hadapan dosen dan audiens mahasiswa, proyek membutuhkan identitas visual dan penamaan yang:
1. Lugas, berakar dari bahasa Indonesia, dan tidak berkesan buatan generator AI (anti-slop).
2. Memiliki makna teknis yang relevan dengan mata kuliah Sistem Operasi.
3. Mudah diingat dan dapat diaplikasikan konsisten pada tiga antarmuka web (`dash`, `demo`, `kendali`).

## Nama: Bagirata

Nama yang dipilih adalah **Bagirata**.

### Makna Teknis Sistem Operasi
1. **Bagi Beban Jaringan**: HAProxy membagi antrean request HTTP secara merata (*round-robin*) ke tiga worker (masing-masing 33% saat normal, 50% saat salah satu mati).
2. **Bagi Kuota Komputasi (CFS)**: Linux kernel Completely Fair Scheduler (CFS) membagi jatah waktu CPU secara adil (`cpu.max = 50000 100000`) sehingga tidak ada proses nakal yang memonopoli CPU host.
3. **Bagi Isolasi Memori**: cgroups v2 membatasi pemakaian RAM masing-masing worker maksimal 128 MB (`memory.max = 134217728`), menjaga keadilan alokasi sumber daya di tingkat OS.

## Penerapan Antarmuka

| Domain / Port | Halaman | Judul Header | Subjudul |
| :--- | :--- | :--- | :--- |
| `dash.go4.my.id` (8090) | Dashboard Teknis | **Bagirata** | Kluster pembagi beban dan toleransi kegagalan berbasis kontrol kernel OS |
| `demo.go4.my.id` (8091) | Demo Audiens | **Bagirata Demo** | Kirim beban, amati tiga server membagi tugas secara adil |
| `kendali.go4.my.id` (8092) | Panel Presenter | **Bagirata Kendali** | Kode kelas, simulasi beban tinggi, dan injeksi kegagalan server |

## Panduan Komunikasi Presentasi

- **Jangan gunakan kalimat berbunga-bunga** seperti "solusi mutakhir berbasis kecerdasan modern" atau jargon korporat kosong.
- **Gunakan fakta arsitektur**:
  - "Nama proyek ini Bagirata karena tugas utamanya adalah menegakkan keadilan pembagian sumber daya, baik paket jaringan via load balancer maupun kuota komputasi via kernel Linux cgroups."
  - "Saat satu server mati, sistem operasi dan reverse proxy otomatis mengatur ulang porsi bagi rata dari 33% ke 50% tanpa menjatuhkan koneksi pengguna."

# 0011 - Evaluasi Komparatif Pemilihan Load Balancer: HAProxy vs Nginx

- Tanggal: 30 Nov 2026
- Status: accepted
- Tema: A (Sistem Mini Kluster)

## 1. Konteks

Dalam merancang kluster load balancing dan failover untuk demonstrasi prinsip sistem operasi, terdapat dua kandidat reverse proxy paling umum: **HAProxy** dan **Nginx (Open Source)**. Keputusan arsitektur harus memenuhi syarat transparansi sistem operasi, toleransi kegagalan tanpa jeda (*zero downtime*), dan kemampuan telemetri status *real-time*.

## 2. Perbandingan Teknis

| Fitur Kunci | HAProxy 2.9 (Open Source) | Nginx (Open Source / Gratis) | Dampak pada Proyek Bagirata |
| :--- | :--- | :--- | :--- |
| **Active Health Check** | **Tersedia bawaan** (`check inter 1s fall 2`). Mengirim paket probe aktif tiap 1 detik. | **TIDAK ADA** di versi gratis (harus beli Nginx Plus berbayar, atau modul pihak ketiga). Nginx gratis hanya *passive check* (menunggu request pengunjung gagal dulu baru server ditandai mati). | **Sangat krusial untuk demo failover.** Dengan HAProxy, begitu kontainer dimatikan, HAProxy mendeteksinya secara independen dalam ~2 detik tanpa mengorbankan request mahasiswa. |
| **Option Redispatch & In-flight Retry** | **Ada bawaan** (`option redispatch 1`, `retry-on all-retryable-errors`). Jika koneksi menyentuh atau sedang in-flight pada server yang membeku, otomatis di-retry dan dialihkan ke server sehat dalam 2 detik. | Memerlukan konfigurasi kompleks dengan direktif `proxy_next_upstream` dan sering kali drop pada in-flight request. | Menjamin **0 request gagal** saat failover diuji dengan 30.000 request maupun saat freeze mendadak. |
| **Metrik & Dashboard Real-Time** | **Ada bawaan** (halaman stats di port 8404/8405 dengan ekspor CSV instan). | Di versi gratis hanya ada stub stat sangat dasar (`active connections`), tidak ada rincian per-worker. | Dashboard Python dapat membaca data CSV tiap detik tanpa overhead eksternal. |
| **Fokus Arsitektur** | Dibuat khusus dari awal hanya untuk satu tugas: **perutean soket jaringan & load balancing performa tinggi**. | Dibuat sebagai web server file statis yang kemudian ditambahi fungsi proxy. | Kode konfigurasi HAProxy jauh lebih ringkas, eksplisit, dan representatif untuk mata kuliah Sistem Operasi. |

## 3. Keputusan

Memilih **HAProxy 2.9-alpine** sebagai load balancer utama di depan tiga worker node container.

## 4. Konsekuensi

- Sistem memperoleh kemampuan *active health probing* dan *automatic redispatch* secara *out-of-the-box*.
- Pengujian failover 30.000 request terbukti sukses 100% tanpa ada satu pun koneksi yang *drop*.
- Seluruh metrik per-server dapat diekspos melalui endpoint CSV internal untuk dikonsumsi oleh dashboard visual dan script pengujian otomatis.

## 5. Ringkasan Jawaban Sidang / Presentasi

> *"Nginx versi open source hanya mendukung passive health check, di mana sistem harus mengorbankan request pengguna sampai gagal sebelum menyadari sebuah server mati. Sebaliknya, HAProxy menyediakan active health probing, dynamic tree rebalancing, dan automatic redispatch bawaan, sehingga kluster Bagirata dapat melakukan failover otomatis dengan 0 request gagal secara deterministik."*

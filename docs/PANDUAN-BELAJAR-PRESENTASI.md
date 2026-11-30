# Panduan Belajar & Pertahanan Presentasi: Bagirata

Dokumen ini adalah ringkasan konsep, data metrik empiris, panduan arsitektur, dan antisipasi pertanyaan dosen untuk ujian/presentasi proyek akhir Sistem Operasi:
- **Tema**: Tema A - Sistem Mini Kluster (Load Balancing dan Failover)
- **Nama Proyek**: Bagirata
- **Lingkungan**: Ubuntu 24.04 LTS, Linux Kernel 6.8, Podman 4.9.3, Cgroups v2

---

## 1. Pemetaan Komponen Proyek ke Konsep Inti Sistem Operasi

Dosen Sistem Operasi akan menilai bagaimana kamu mengaitkan aplikasi (HAProxy, Container) ke mekanisme internal kernel Linux:

| Komponen Proyek | Konsep Inti OS | Mekanisme di Kernel Linux | File / Bukti Konkret |
| :--- | :--- | :--- | :--- |
| **Isolasi Node Worker** | Virtualisasi OS & Process Isolation | **Linux Namespaces** (PID, UTS, MNT, IPC, NET) | Tiap worker punya routing table, hostname, dan process tree terisolasi (`worker1`, `worker2`, `worker3`). |
| **Batas CPU (0.5 Core)** | Process Scheduling & CPU Quota | **CFS (Completely Fair Scheduler)** bandwidth control via `cpu.max = 50000 100000` | Kernel melakukan *throttling* saat thread melebihi kuota 50 ms per 100 ms periode. |
| **Batas RAM (128 MB)** | Memory Management & Virtual Memory | **Cgroups v2 Memory Controller** (`memory.max = 134217728`, `memory.swap.max = 0`) | Kernel menahan alokasi halaman memori (`page cache` + `anon`) agar tidak melewati batas fisik host. |
| **Telemetri Real-time** | Kernel Virtual Filesystem | **/sys/fs/cgroup** (pseudo-filesystem virtual) | Membaca langsung metrik akurat `cpu.stat` (`usage_usec`) dan `memory.current` tanpa overhead proses eksternal. |
| **Jaringan Antar-Node** | Network Stack & Virtual Devices | **Linux Virtual Bridge (`osnet`)** + `veth` (virtual ethernet pairs) | Routing packet intra-kernel di subnet privat `10.89.0.0/24`, latensi 0.07 ms. |
| **Load Balancing (Layer 7)**| Algoritma Penjadwalan Antrean | **Dynamic Round-Robin Scheduling** pada antrean connection pool | HAProxy membagi state koneksi bergiliran ke connection socket worker 1, 2, dan 3. |
| **Deteksi Kegagalan (Failover)** | Heartbeat, Timeout, & IPC Socket | **TCP Socket Non-blocking Polling** (`inter 1s fall 2 rise 2`) | Kernel mendeteksi kegagalan handshake TCP SYN saat container di-pause (4.3 detik). |
| **Penyelamatan Request** | Socket Error Handling & Resilience | **TCP RST Detection & Redispatch** (`option redispatch`, `retries 3`) | Paket yang menuju ke socket beku dialihkan ke worker sehat tanpa error HTTP 500 ke klien. |

---

## 2. Ringkasan Data Bukti Empiris (Kunci Jawaban Angka)

Hafalkan atau gunakan angka-angka terukur ini untuk slide dan sesi tanya-jawab:

### Uji 1: Topologi & Konektivitas (`T1-connectivity`)
- **Metrik**: Latensi intra-kernel antar-node = **0.056 ms - 0.101 ms** (rata-rata **0.073 ms**).
- **Status**: 100% packet delivered (0% loss), semua node berstatus `UP`.
- **Evaluasi Rubrik**: Lolos mutlak di bawah batas toleransi 5 ms.

### Uji 2: Pembagian Beban (`T2-loadbalancing`)
- **Beban**: 5.000 request HTTP (concurrency 20) via ApacheBench.
- **Hasil**: **0 request gagal**, throughput **3.708 request/detik**.
- **Sebaran Beban**: Presisi matematis seimbang (Server 1: 1.667, Server 2: 1.667, Server 3: 1.666).
- **Rasio Porsi**: Tepat 33.3% per node (33% - 33% - 34% dinamis).

### Uji 3: Failover Tanpa Downtime (`T3-failover`)
- **Beban**: 30.000 request HTTP saat Server 2 dimatikan paksa (`podman pause`).
- **Waktu Deteksi**: 2.3 detik (peringatan `1/2`), **4.3 detik** (dinyatakan `DOWN` penuh).
- **Downtime Layanan**: **0 detik (Zero Failed Requests)**.
- **Penyelamat**: Opsi HAProxy `retries 3` dan `option redispatch`.
- **Waktu Pemulihan**: 3.0 detik setelah `unpause` (2 kali health-check berturut-turut sukses). Porsi beban otomatis pulih ke sepertiga.

### Uji 4: Penegakan Batas Resource Kernel (`T4-stress`)
- **Beban**: `stress-ng --cpu 2 --vm 1 --vm-bytes 100M` di dalam Worker 1.
- **Batas Kernel**: CPU kuota 0.5 core (`50000 100000`), RAM kuota 128 MB (`134217728`).
- **Hasil Terukur**:
  - CPU tertahan di **46.8%** (93.5% dari batas kuota 50%), tidak pernah bisa mencuri core milik host atau worker lain.
  - Tercatat **597 periode CPU throttling** oleh kernel Linux CFS.
  - RAM puncak tertahan di **77.82 MB** (jauh di bawah batas OOM 128 MB).
  - Layanan web tetap merespons (30/30 curl sukses HTTP 200).

### Uji 5: Klien Asinkronus Mandiri (`T6-client-async`)
- **Beban**: 100 request HTTP @ 200 req/s via Pure Client-Side Fetch Engine langsung dari browser eksternal.
- **Hasil Terukur**: **100 sukses (0 gagal)** dalam **0.91 detik** (throughput efektif 110 req/s).
- **Latensi RTT Riil**: **p50 = 18 ms**, **p95 = 35 ms** (mencakup overhead enkripsi TLS Cloudflare Anycast).
- **Sebaran Server Personal**: Server 1: 33 req (33%), Server 2: 33 req (33%), Server 3: 34 req (34%).
- **Kapasitas Multi-Ponsel**: Dihitung secara matematis (40 HP @ 100 req/s = 4.000 req/s, kebutuhan bandwidth 6,4 Mbps vs kapasitas 20 Mbps).

---

## 3. Ekosistem Antarmuka Web & Aksesibilitas

Kluster Bagirata dilengkapi lima endpoint terpadu yang dapat diakses publik via Cloudflare Tunnel terenkripsi:

| URL Publik | Port Lokal | Fungsi & Karakteristik Desain |
| :--- | :--- | :--- |
| `https://dash.go4.my.id` | `127.0.0.1:8090` | **Dashboard Observabilitas**: Desain pas satu layar (*single viewport*, tanpa scroll), animasi aliran request SVG, pembacaan CPU/RAM langsung dari cgroup v2, serta toggle Mode Terang/Gelap ramah proyektor. |
| `https://demo.go4.my.id` | `127.0.0.1:8091` | **Halaman Audiens**: **Pure Client-Side Async Engine** yang memungkinkan puluhan mahasiswa mengirim request bersama secara paralel langsung dari browser HP masing-masing dengan pencatatan latensi end-to-end (p50/p95) dan kartu sebaran server personal. |
| `https://kendali.go4.my.id` | `127.0.0.1:8092` | **Panel Presenter**: Terproteksi kode 6 digit, pemicu simulasi beban tinggi (10.000 req, 30s/60s burst), tombol matikan server dengan auto-heal 45s, dan fitur **QR Code Layar Penuh (Central Modal)**. |
| `https://os.go4.my.id` | `127.0.0.1:8080` | **Pintu Masuk Web Utama**: Mengembalikan identitas worker aktif (`worker1`, `worker2`, `worker3`) bergantian sesuai siklus Round-Robin. |
| `https://stats.go4.my.id` | `127.0.0.1:8404` | **HAProxy Native Telemetry**: Halaman metrik bawaan HAProxy terproteksi Basic Auth untuk audit teknis mendalam. |

---

## 4. Struktur 10 Slide Presentasi (Siap Pakai)

Rincian lengkap dan naskah presenter tersedia di `docs/bagirata-presentation-slide.md`:
1. **Slide 1**: Judul Proyek, Tema A Mini Kluster, dan Identitas Bagirata.
2. **Slide 2**: Masalah Dunia Nyata: Kerapuhan Server Tunggal & Resiko OOM Killer.
3. **Slide 3**: Arsitektur 1 Pintu Masuk, 3 Server Pekerja, dan Isolasi Podman Bridge.
4. **Slide 4**: Lapisan OS 1: Penjadwalan CPU Linux CFS & Pembatasan 0.5 Core.
5. **Slide 5**: Lapisan OS 2: Isolasi Memori Cgroups v2 & Lokalisasi OOM Killer.
6. **Slide 6**: Lapisan OS 3: Penanganan Soket Jaringan TCP, Epoll, dan Dynamic Round-Robin.
7. **Slide 7**: Toleransi Kegagalan: Active Health Probing & Dynamic Tree Rebalancing.
8. **Slide 8**: Bukti Empiris Benchmark Uji T1-T4 di VPS Ubuntu Riil.
9. **Slide 9**: Desain UI/UX: Dashboard Tanpa Scroll, Mode Terang Proyektor, & QR Sentral.
10. **Slide 10**: Kesimpulan Rekayasa Sistem & Sesi Tanya Jawab Interaktif.

---

## 5. Antisipasi Pertanyaan Dosen (Q&A Defense)

### Q1: *"Kenapa menggunakan container di 1 VPS, bukan 4 laptop fisik seperti di buku panduan?"*
> **Jawaban**:
> *"Kami memilih pendekatan virtualisasi container karena merefleksikan arsitektur cloud-native modern. Menggunakan container pada satu host justru memungkinkan kami mendemonstrasikan fitur kernel Linux tingkat lanjut secara presisi, yaitu **Cgroups v2** dan **Linux Namespaces**. Selain itu, sistem ini 100% *reproducible* tanpa ketergantungan pada kondisi fisik kabel atau baterai laptop. Kami secara jujur mencatat di laporan bahwa latensi jaringan yang diukur adalah latensi intra-kernel (0.07 ms)."*

### Q2: *"Bagaimana HAProxy bisa memastikan nol request gagal saat salah satu worker mati mendadak?"*
> **Jawaban**:
> *"Kuncinya ada pada dua direktif di konfigurasi HAProxy: `retries 3` dan `option redispatch`. Ketika worker 2 dibekukan (`podman pause`), koneksi TCP yang sedang menuju ke sana akan mengalami timeout soket. Alih-alih mengembalikan error 502/504 ke pengguna, HAProxy segera membatalkan percobaan ke worker tersebut dan me-redispatch (mengalihkan) paket ke antrean worker lain yang berstatus sehat."*

### Q3: *"Apa bedanya cgroups v1 dan cgroups v2 yang kalian gunakan di proyek ini?"*
> **Jawaban**:
> *"Cgroups v1 memiliki hierarki terpisah untuk setiap controller (CPU, memori, I/O terpisah di direktori berbeda), yang sering menyebabkan inkonsistensi saat proses dibatasi secara multi-resource. Di Ubuntu 24.04 ini kami menggunakan **Cgroups v2 (unified hierarchy)** di mana satu proses/container berada dalam satu path hierarki tunggal (`/sys/fs/cgroup/machine.slice/...`). Pengendalian alokasi CPU (`cpu.max`) dan memori (`memory.max`) berjalan selaras dan dimonitor langsung oleh kernel."*

### Q4: *"Dari mana dashboard mendapatkan data CPU dan RAM? Apakah memanggil perintah `podman stats`?"*
> **Jawaban**:
> *"Tidak, kami sengaja tidak menggunakan `podman stats` karena perintah tersebut lambat dan perhitungan persentase CPU-nya sering tidak konsisten. Dashboard Python kami membaca langsung file virtual kernel di `/sys/fs/cgroup/.../cpu.stat` (mengambil selisih `usage_usec` per detik) dan `memory.current`. Pendekatan ini adalah pembacaan *zero-overhead* langsung ke memori kernel Linux."*

### Q5: *"Apakah bandwidth VPS 20 Mbps dan soket kernel aman saat puluhan audiens menembak bersamaan via Cloudflare Tunnel?"*
> **Jawaban**:
> *"Sangat aman. Sistem ini dilindungi oleh dua lapisan arsitektur dan efisiensi payload tingkat tinggi:*
> 1. ***Cloudflare Anycast Shock-Absorber***: Koneksi TCP/TLS dari puluhan HP mahasiswa diterminasi di CDN Cloudflare Edge, bukan langsung di VPS. Antara Cloudflare dan VPS hanya ada **satu koneksi tunnel terkompresi berbasis QUIC/HTTP2** (`cloudflared-os`). Kernel VPS tidak menanggung ribuan soket TCP publik `SYN_RECV` atau `TIME_WAIT`.
> 2. ***Kalkulasi Bandwidth Matematis***: Payload respon `os.go4.my.id` sengaja dibuat ultra-minimalis: 8 byte teks (`node-11`) + ~180 byte header HTTP = **~200 byte per transaksi**. Jika 40 mahasiswa serentak menembak `100 req/s` (= 4.000 req/s total), konsumsi jaringan hanya $4.000 \times 200\text{ byte} = 800\text{ KB/detik} \approx 6,4\text{ Mbps}$. Angka ini hanya 32% dari batas bandwidth 20 Mbps VPS kami.
> 3. ***Ketahanan Memori & CPU***: RAM terpakai VPS saat ini stabil di **517 MB dari 2,0 GB** (1,4 GB atau 74% memori bebas). HAProxy menangani ribuan koneksi lokal via system call `epoll()` non-blocking yang hanya mengonsumsi ~20 MB RAM, dan Cgroups v2 menjamin ketiga worker tidak bisa menggunakan lebih dari 1,5 core, menyisakan 0,5 core khusus untuk daemon tunnel dan kernel.*"

### Q6: *"Kenapa output `os.go4.my.id` hanya berupa teks polos seperti 'worker1' bukan web HTML kaya?"*
> **Jawaban**:
> *"Teks tersebut sengaja dibuat ringan (hanya 8 byte) sebagai pembuktian ilmiah kinerja sistem operasi murni. Tujuannya adalah menguji throughput soket jaringan dan siklus penjadwalan CPU tanpa terdistorsi oleh overhead rendering HTML/CSS. Selain itu, output deterministik ini memungkinkan script uji `t2-loadbalancing.sh` memvalidasi secara matematis apakah pembagian beban benar-benar tepat 33% per server."*

### Q7: *"Apakah algoritma Round-Robin ini hanya circular array statis?"*
> **Jawaban**:
> *"Bukan. Jika hanya circular array statis, saat Worker 2 mati, 1 dari 3 request pengunjung akan menerima pesan error connection refused. HAProxy menggunakan **Dynamic Tree Rebalancing**: daftar server aktif dikelola secara dinamis oleh *health probe state machine*. Saat Worker 2 gagal merespons 2 kali berturut-turut (`fall 2`), ia dicabut dari pohon putaran, dan porsi beban otomatis dihitung ulang menjadi 50%-50% antara Worker 1 dan 3."*

### Q8: *"Bagaimana kalian merancang antarmuka agar optimal saat dipresentasikan di depan kelas?"*
> **Jawaban**:
> *"Kami menerapkan prinsip desain anti-slop: antarmuka dashboard dirancang pas satu layar (*single-viewport*) tanpa scrolling vertikal sehingga seluruh metrik dan animasi SVG muat di resolusi proyektor kelas. Kami juga menambahkan toggle **Mode Terang Proyektor** dengan latar off-white hangat (`#f8fafc`) berdaya kontras tinggi agar tidak pudar di layar LCD proyektor."*

### Q9: *"Apa perbedaan simulasi beban dari Panel Presenter vs Beban dari Ponsel Mahasiswa?"*
> **Jawaban**:
> *"Keduanya memiliki peran komplementer untuk membuktikan keandalan sistem operasi dari dua sisi yang berbeda:
> - **Simulasi Presenter (Server-Side Ingestion)**: Berjalan secara lokal di dalam VPS menembak `127.0.0.1:8080` hingga 50.000 request dengan laju hingga 1.000 req/s. Tujuannya adalah **stress testing batas internal sistem**: memaksa kernel Linux CFS melakukan *throttling* CPU (tercatat 597 kali pembatasan), menguji saturasi memori cgroup (tertahan di 77,8 MB), dan membuktikan *zero-downtime failover* saat salah satu kontainer dimatikan paksa di bawah beban jenuh.
> - **Simulasi Audiens (Pure Client-Side Async Ingestion)**: Berjalan langsung di browser HP mahasiswa menggunakan `fetch()` asinkronus independen melalui Cloudflare Tunnel. Tujuannya adalah **pengujian konkurensi dunia nyata**: membuktikan bahwa kluster mampu melayani koneksi paralel dari puluhan perangkat heterogen (beragam provider seluler dan Wi-Fi kampus) tanpa saling mengunci (lock-free), sekaligus mencatat latensi round-trip (p50/p95) langsung dari sudut pandang pengguna.*"

---

## 6. Skenario Live Demo Kelas (3 Menit)

1. **Buka Proyektor**: Tampilkan `https://dash.go4.my.id` di layar utama.
2. **Buka Kendali**: Presenter membuka `https://kendali.go4.my.id` di laptop.
3. **Bagikan QR**: Klik tombol `[Perbesar QR (Layar Penuh)]` di panel kendali agar seluruh kelas memindai tautan `https://demo.go4.my.id`.
4. **Beban Bersama**: Minta beberapa rekan kelas menekan tombol kirim beban (100 request). Layar dashboard akan menampilkan animasi titik-titik biru terbagi seimbang ke 3 server.
5. **Injeksi Kegagalan**: Klik `[Matikan Server 2]`. Dalam ~2,3 detik (deteksi internal HAProxy) hingga 3 detik (update visual dashboard, konsisten dengan batas uji T3 4,3s), Server 2 berubah merah (`MATI`), dan label porsi otomatis berubah menjadi `50% - 50%` tanpa ada error.
6. **Beban Ekstrem**: Tembak `[10.000 Request (Fast)]` atau burst 30 detik. Dashboard membuktikan ribuan request tetap terlayani dengan 0 error.
7. **Pemulihan Otomatis**: Server 2 hidup kembali otomatis setelah 45 detik (*auto-heal*), status kembali hijau (`HIDUP`), dan porsi terbagi rata kembali ke 33%.

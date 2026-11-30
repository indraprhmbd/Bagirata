# Slide Presentasi: Bagirata

> Panduan slide presentasi komprehensif untuk Tugas Besar Sistem Operasi.
> Fokus: Pemahaman konsep kernel sistem operasi, arsitektur terdistribusi, dan desain antarmuka demo langsung.

---

## Ringkasan Slide Deck

| No | Judul Slide | Topik Sistem Operasi | Aksi Demo Langsung |
| :--- | :--- | :--- | :--- |
| **01** | Judul & Identitas | Pengantar Proyek Bagirata | Tampilkan Dashboard Utama |
| **02** | Akar Masalah | Kerapuhan Server Tunggal & OOM Killer | Penjelasan Skenario Kegagalan |
| **03** | Arsitektur Sistem | Isolasi Namespace & Jaringan Bridge | Diagram Interaktif Alur Data |
| **04** | Kontrol CPU (CFS) | Linux Completely Fair Scheduler & cgroup v2 | Pembuktian Batas 0.5 Core |
| **05** | Isolasi Memori | Manajemen Memori Linux & Pencegahan OOM | Pembuktian Kuota 128 MB |
| **06** | Jaringan & Soket | TCP Handshake, Multiplexing, Non-blocking I/O | Live Load Test dari Ponsel Audiens |
| **07** | Toleransi Kegagalan | Health Probing, Dynamic Tree, Redispatch | Simulasi Matikan Server 2 |
| **08** | Bukti Empiris | Benchmark T1-T4 di VPS Ubuntu | Tabel Data Uji Riil |
| **09** | Desain UI/UX | Tampilan Proyektor, Favicon, Aksesibilitas | Uji Toggle Mode Terang/Gelap |
| **10** | Kesimpulan & Tanya Jawab | Prinsip Rekayasa Sistem Operasi | QR Fullscreen untuk Dosen/Audiens |

---

## Slide 01: Judul & Identitas Proyek

### Tampilan Visual Slide
- **Judul Utama**: BAGIRATA
- **Subjudul**: Kluster Pembagi Beban dan Toleransi Kegagalan Berbasis Kontrol Sumber Daya Sistem Operasi
- **Badge Kunci**: Linux Cgroups v2 · HAProxy 2.9 · Podman Bridge · Cloudflare Tunnel
- **Informasi Tim**: Mata Kuliah Sistem Operasi, Semester 5, Tahun 2026

### Naskah Penyampaian (Presenter)
> "Selamat pagi Bapak/Ibu dosen dan rekan-rekan. Proyek akhir kami berjudul **Bagirata**.
> Nama ini mencerminkan prinsip keadilan alokasi sumber daya di dalam sistem operasi: membagi rata antrean paket jaringan pengunjung, serta membatasi secara adil jatah CPU dan RAM pada tiap server pekerja agar sistem tidak pernah tumbang."

### Kaitan Materi Mata Kuliah OS
- Pengenalan peran sistem operasi sebagai pengelola sumber daya (*resource manager*) dan penyedia abstraksi perangkat keras bagi aplikasi di atasnya.

---

## Slide 02: Akar Masalah di Dunia Nyata

### Tampilan Visual Slide
- **Kolom Kiri - Server Konvensional (Monolitik)**:
  - Satu server tunggal (*Single Point of Failure*).
  - Kebocoran memori pada satu fungsi memicu *Out of Memory (OOM) Killer* kernel membunuh seluruh proses web.
  - Lonjakan koneksi TCP membuat tabel *backlog queue* penuh, memicu penolakan koneksi (*connection refused*).
- **Kolom Kanan - Pendekatan Bagirata**:
  - Tiga pekerja independen dalam isolasi proses.
  - Batasan kuota cgroup mencegah proses nakal merebut sumber daya host.
  - Satu server mati, dua server lain mengambil alih beban tanpa downtime.

### Naskah Penyampaian (Presenter)
> "Seringkali sistem web runtuh bukan karena kesalahan logika pemrograman, melainkan karena arsitektur sistem operasi yang rapuh. Jika sebuah aplikasi dijalankan langsung pada satu server tanpa batasan, satu proses yang mengalami memory leak akan membuat kernel kehabisan memori. Akibatnya, kernel memanggil OOM Killer untuk mematikan proses web secara paksa. Bagirata menyelesaikan masalah ini dari akarnya: memecah beban ke tiga kontainer independen yang disekat secara ketat oleh kernel."

### Kaitan Materi Mata Kuliah OS
- **Manajemen Proses**: *Process lifecycle*, *process termination*, dan *cascading crash*.
- **Manajemen Memori**: Penanganan *out of memory*, alokasi memori fisik, dan *page fault*.

---

## Slide 03: Arsitektur Sistem Bagirata

### Tampilan Visual Slide
- **Diagram Topologi**:
  `Pengunjung (Kamera HP/Browser)` -> `Cloudflare Tunnel (TLS)` -> `HAProxy (10.89.0.10:8080)`
  - Jalur 1 -> `Worker 1 (10.89.0.11:80)` [0.5 CPU, 128 MB RAM]
  - Jalur 2 -> `Worker 2 (10.89.0.12:80)` [0.5 CPU, 128 MB RAM]
  - Jalur 3 -> `Worker 3 (10.89.0.13:80)` [0.5 CPU, 128 MB RAM]
- **Tiga Karakteristik Arsitektur**:
  1. *Zero Public Ingress*: Tidak ada port VPS yang dibuka langsung ke internet publik.
  2. *Isolated Bridge Network*: Komunikasi kontainer berada di subnet privat `10.89.0.0/24`.
  3. *Stateless Workers*: Masing-masing pekerja menjalankan Alpine Linux ringan dengan busybox httpd.

### Naskah Penyampaian (Presenter)
> "Dapat kita lihat pada diagram arsitektur, pengunjung tidak pernah mengakses server aplikasi secara langsung. Pintu masuk tunggal dikelola oleh HAProxy. Di belakangnya terdapat tiga server pekerja berbasis Alpine Linux pada jaringan bridge virtual terisolasi. Seluruh komunikasi publik diamankan melalui tunnel terenkripsi tanpa mengekspos port mentah di firewall host."

### Kaitan Materi Mata Kuliah OS
- **Isolasi Namespace**: Linux network namespace (`netns`), mount namespace, dan IPC namespace yang membentuk fondasi kontainerisasi modern.

---

## Slide 04: Kontrol CPU Kernel (Linux CFS & Cgroups v2)

### Tampilan Visual Slide
- **Konsep Inti**: *Completely Fair Scheduler (CFS)* pada Kernel Linux.
- **Konfigurasi Cgroup v2**:
  - Parameter: `cpu.max = 50000 100000`
  - Periode: 100.000 mikrodetik (100 ms).
  - Kuota: 50.000 mikrodetik (50 ms).
  - Jatah Maksimal: Tepat 0.5 core CPU per kontainer.
- **Grafik / Ilustrasi**:
  - Walaupun kontainer diserang proses komputasi berat (`stress-ng --cpu 2`), penggunaan CPU mentok pada batas 46,8-50%, menjamin host sistem operasi tetap responsif.

### Naskah Penyampaian (Presenter)
> "Bagaimana sistem operasi mencegah server pekerja membajak CPU host? Kami memanfaatkan Linux Cgroups versi 2 melalui CFS (Completely Fair Scheduler). Kami set nilai `cpu.max` ke 50.000 berbanding 100.000. Artinya, dalam tiap jendela waktu 100 milidetik, kernel hanya memberi izin kontainer tersebut mengeksekusi instruksi CPU selama 50 milidetik. Kami telah mengujinya dengan stress-ng: CPU worker stabil terkunci di angka 46,8 persen dan tidak bisa mencuri jatah worker lainnya."

### Kaitan Materi Mata Kuliah OS
- **Penjadwalan CPU**: Algoritma CFS berbasis *virtual runtime* (`vruntime`), kuota waktu (*time slice*), dan pencegahan *CPU starvation*.

---

## Slide 05: Isolasi Memori & Proteksi OOM

### Tampilan Visual Slide
- **Konfigurasi Cgroup Memori**:
  - Parameter: `memory.max = 134217728` (Tepat 128 MB).
  - Parameter: `memory.swap.max = 0` (Mencegah swapping yang memperlambat disk I/O).
- **Mekanisme Kernel Linux**:
  1. Kontainer meminta alokasi heap via `brk()` atau `mmap()`.
  2. Memory controller cgroup memeriksa total akumulasi halaman fisik (*anonymous memory* + *page cache*).
  3. Jika melampaui 128 MB, kernel mengisolasi terminasi hanya di dalam cgroup kontainer tersebut, tanpa mengganggu sistem operasi induk.

### Naskah Penyampaian (Presenter)
> "Pada aspek memori, kami mengunci batas RAM per worker tepat 128 Megabyte menggunakan `memory.max` tanpa swap. Ini memastikan prediktabilitas performa I/O. Jika terjadi lonjakan alokasi memori di Worker 1, kernel Linux hanya akan mereklamasi memori atau mematikan proses di dalam cgroup Worker 1. Host Ubuntu dan Worker 2 serta 3 tetap berjalan normal tanpa gangguan."

### Kaitan Materi Mata Kuliah OS
- **Manajemen Memori Virtual**: Alokasi halaman memori (*paging*), proteksi memori, kontrol cgroup v2, dan mekanisme OOM Killer.

---

## Slide 06: Mekanisme Jaringan & Penjadwalan Round-Robin

### Tampilan Visual Slide
- **Pintu Masuk Soket**: Non-blocking event-driven I/O via Linux `epoll()`.
- **Algoritma Round-Robin**:
  - Request 1 -> Worker 1 (10.89.0.11)
  - Request 2 -> Worker 2 (10.89.0.12)
  - Request 3 -> Worker 3 (10.89.0.13)
  - Request 4 -> Kembali ke Worker 1
- **Karakteristik Pembagian Beban**:
  - Status 3 Worker Aktif: Rasio beban terbagi rata `33% - 33% - 34%` secara konsisten.
  - Bukti langsung pada domain `os.go4.my.id`: Tiap refresh menghasilkan respon identitas worker yang bergantian.

### Naskah Penyampaian (Presenter)
> "Di lapisan jaringan, HAProxy memanfaatkan system call Linux `epoll` untuk menangani ribuan koneksi bersamaan secara asinkron tanpa memboroskan thread kernel. Algoritma Round-Robin memutar antrean secara adil ke tiga server pekerja. Itulah mengapa ketika kita merefresh halaman aplikasi web utama, teks worker1, worker2, dan worker3 muncul secara bergantian."

### Kaitan Materi Mata Kuliah OS
- **I/O & Jaringan**: *Socket programming*, penanganan koneksi konkurensi tinggi, *asynchronous non-blocking I/O*, dan antrean paket jaringan.

---

## Slide 07: Toleransi Kegagalan (Failover Otomatis)

### Tampilan Visual Slide
- **Protokol Health Check**:
  - Probe TCP aktif tiap 1.000 ms (`inter 1000`).
  - Ambang batas kematian: 2 kali gagal merespons berturut-turut (`fall 2`).
  - Ambang batas pemulihan: 2 kali sukses merespons berturut-turut (`rise 2`).
- **Dynamic Tree Rebalancing**:
  - Saat Worker 2 dimatikan: Daftar runtuh dari `[1, 2, 3]` menjadi `[1, 3]`.
  - Porsi otomatis disesuaikan secara instan dari `33%-33%-34%` menjadi `50% - 50%`.
- **Option Redispatch**:
  - Request yang terjebak di tengah proses kematian kontainer otomatis dikirim ulang ke server sehat tanpa menimbulkan error HTTP 500 ke pengunjung.

### Naskah Penyampaian (Presenter)
> "Apa yang terjadi jika salah satu server tiba-tiba mati? HAProxy mengirimkan probe tiap satu detik. Ketika Worker 2 berhenti merespons sebanyak dua kali, ia langsung dicoret dari pohon server aktif. Dalam waktu kurang dari 4,3 detik, porsi beban dihitung ulang menjadi 50 persen ke Worker 1 dan 50 persen ke Worker 3. Fitur `option redispatch` memastikan tidak ada pengunjung yang menerima pesan error."

### Kaitan Materi Mata Kuliah OS
- **Keandalan Sistem (*Fault Tolerance*)**: Deteksi kegagalan proses, *state machine monitoring*, dan *graceful degradation*.

---

## Slide 08: Hasil Uji Empiris di Server Riil

### Tampilan Visual Slide
- **Tabel Hasil Pengujian Rubrik**:

| Pengujian | Skenario | Hasil Terukur | Keterangan Rubrik |
| :--- | :--- | :--- | :--- |
| **Uji T1** | Konektivitas & Latensi Antar-Kontainer | RTT 0,068 s.d. 0,071 ms | Memenuhi syarat rubrik (< 5 ms) |
| **Uji T2** | Pembagian Beban (5.000 Request) | 1.667 / 1.667 / 1.666 (0 gagal) | Round-Robin presisi matematis 33% |
| **Uji T3** | Failover Dinamis (30.000 Request) | 30.000 sukses, 0 gagal, deteksi 4,3s | Beban beralih ke 50%-50% tanpa drop |
| **Uji T4** | Pembatasan Stres CPU & Memori | CPU 46,8% (max 50%), RAM 77,8 MB | Cgroup clamp bekerja sempurna |

### Naskah Penyampaian (Presenter)
> "Kami menguji sistem ini langsung di lingkungan VPS Ubuntu 24.04. Hasilnya: latensi internal antar-kontainer berada di bawah 0,1 milidetik. Pada uji beban 5.000 request, sebaran terbagi presisi sepertiga per server tanpa ada 1 pun request gagal. Bahkan saat diserang 30.000 request bersamaan sambil mematikan salah satu kontainer, seluruh 30.000 request selesai sukses."

### Kaitan Materi Mata Kuliah OS
- **Evaluasi Kinerja Sistem**: Pengukuran *latency*, *throughput*, utilisasi sumber daya, dan pengujian keandalan berbasis metrik kuantitatif.

---

## Slide 09: Desain UI/UX & Interaktivitas Audiens

### Tampilan Visual Slide
- **Tiga Antarmuka Web Terintegrasi**:
  1. `dash.go4.my.id`: Dashboard visual satu layar (*single-viewport*, tanpa scroll), animasi SVG alur request, metrik CPU/RAM riil.
  2. `demo.go4.my.id`: Halaman audiens untuk mengirim request bersama dari perangkat masing-masing via Server-Sent Events (SSE).
  3. `kendali.go4.my.id`: Panel presenter dengan proteksi kode 6 digit, simulasi beban besar (hingga 50.000 req), dan modal QR Code fullscreen.
- **Standar Desain Ramah Proyektor**:
  - Mode Terang (*Light Mode*) bertema *warm slate off-white* (`#f8fafc` dan teks `#0f172a`), berdaya kontras tinggi di ruang kelas tanpa menyilaukan mata.
  - Tipografi offline: Fira Sans dan Fira Code, bebas ketergantungan CDN eksternal.

### Naskah Penyampaian (Presenter)
> "Agar presentasi ini dapat dirasakan langsung oleh seluruh ruangan, kami membangun antarmuka web khusus. Dashboard proyektor dirancang pas satu layar tanpa scroll dengan mode terang kontras tinggi. Audiens dapat membuka ponsel, memindai QR code dari proyektor, dan mengirim beban request secara bersamaan untuk melihat animasi distribusinya secara real-time."

### Kaitan Materi Mata Kuliah OS
- **Human-Computer Interaction & Monitoring**: Desain visualisasi telemetri sistem operasi (*observability*), efisiensi *rendering pipeline*, dan komunikasi data real-time via event stream.

---

## Slide 10: Kesimpulan & Sesi Tanya Jawab

### Tampilan Visual Slide
- **Poin Kesimpulan**:
  1. Sistem operasi modern menyediakan kontrol sumber daya yang sangat kuat melalui cgroups dan CFS.
  2. Ketersediaan tinggi (*High Availability*) dicapai melalui isolasi proses dan perutean jaringan dinamis.
  3. Desain arsitektur yang tepat menghasilkan sistem tangguh tanpa pemborosan komputasi.
- **Tautan Akses Cepat**:
  - Dashboard: `https://dash.go4.my.id`
  - Demo: `https://demo.go4.my.id`
  - Kendali: `https://kendali.go4.my.id`
- **Tampilan Utama**: Kode QR Fullscreen untuk audiens dan dosen.

### Naskah Penyampaian (Presenter)
> "Sebagai penutup, Bagirata membuktikan bahwa keandalan sistem berskala besar berakar dari kepatuhan terhadap prinsip dasar sistem operasi: isolasi memori, pembagian waktu CPU yang adil, serta penanganan jaringan yang tangguh. Terima kasih. Kami mengundang Bapak/Ibu dosen dan rekan-rekan untuk mengajukan pertanyaan atau mencoba langsung demo interaktif ini."

---

## Panduan Teknis Live Demo Saat Presentasi

```
Urutan Demo Praktik (Total Durasi: 3 Menit):
1. Buka https://dash.go4.my.id di layar proyektor utama.
2. Buka https://kendali.go4.my.id di laptop presenter.
3. Klik tombol [Perbesar QR (Layar Penuh)] di panel kendali agar audiens memindai URL demo.
4. Audiens membuka https://demo.go4.my.id dan menekan tombol kirim beban (100 request).
5. Layar proyektor akan memperlihatkan titik-titik biru terbagi rata 33% ke Server 1, 2, dan 3.
6. Presenter menekan tombol [Matikan Server 2] di panel kendali.
7. Amati dashboard: Server 2 berubah status menjadi MATI dalam 2 detik, dan porsi beban Server 1 & 3 otomatis naik menjadi 50% - 50%.
8. Presenter menembakkan simulasi beban tinggi 10.000 request: angka request gagal tetap 0.
9. Setelah 45 detik, fitur auto-heal menghidupkan kembali Server 2 dan porsi pulih ke 33%.
```

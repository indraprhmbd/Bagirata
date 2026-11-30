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
  - Walaupun kontainer diserang proses komputasi berat (`stress-ng --cpu 2`), penggunaan CPU terbukti terkunci di angka 46,8% (dari kuota maksimal 50,0%), menjamin host sistem operasi tetap responsif.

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

## Slide 06: Mekanisme Jaringan & Konkurensi Klien Asinkron

### Tampilan Visual Slide
- **Pintu Masuk Soket & Multiplexing**:
  - Cloudflare Anycast Edge -> Single Multiplexed QUIC/HTTP2 Tunnel (`cloudflared-os`) -> HAProxy port 8080 via Linux `epoll()`.
  - Zero Public Ingress: Port publik 80/443 tidak dibuka di firewall host; paket masuk melalui sesi tunnel terenkripsi tunggal, mengeliminasi eksposur port mentah ke bot scanner eksternal.
- **Pure Client-Side Async Engine**:
  - Tiap ponsel audiens mengeksekusi loop `fetch()` asinkronus mandiri secara paralel dengan *controlled sliding window* (maksimal 12 in-flight request per ponsel).
  - Mengukur latensi RTT riil (p50 dan p95) dari jaringan seluler/Wi-Fi masing-masing mahasiswa ke kluster.
- **Kalkulasi Ketahanan Bandwidth & Kapasitas VPS**:
  - Ukuran respon minimalis: 8 byte payload (`node-11`) + ~180 byte header = ~200 byte per request.
  - Skenario kelas (40 mahasiswa serentak @ 100 req/s) dihitung mencapai laju 4.000 req/s.
  - Kebutuhan bandwidth teoritis: $4.000 \times 200\text{ byte} = 800\text{ KB/s} \approx 6,4\text{ Mbps}$ (hanya 32% dari batas bandwidth VPS 20 Mbps).
  - Utilisasi RAM VPS: Stabil di 517 MB terpakai dari 2,0 GB (1,4 GB / 74% memori bebas).

### Naskah Penyampaian (Presenter)
> "Di lapisan jaringan, kami menerapkan arsitektur Pure Client-Side Async Engine. Ketika rekan-rekan audiens menekan tombol Kirim Beban, ponsel masing-masing menjalankan loop fetch asinkron langsung ke endpoint kluster. Seluruh koneksi dari puluhan HP ditampung di Cloudflare Edge Anycast, lalu disalurkan ke VPS melalui satu pipa tunnel terkompresi. HAProxy di dalam VPS menggunakan Linux system call epoll untuk menangani ribuan koneksi tersebut tanpa pemborosan thread. Dengan payload respons yang hanya 200 byte, bahkan jika 40 mahasiswa menembak bersamaan menghasilkan 4.000 request per detik, konsumsi jaringan hanya 6,4 Mbps—sangat aman dari batas 20 Mbps VPS kami."

### Kaitan Materi Mata Kuliah OS
- **I/O & Jaringan**: *Socket programming*, multiplexing I/O (`epoll`), penanganan koneksi konkurensi tinggi, *asynchronous non-blocking I/O*, dan isolasi network namespace.

---

## Slide 07: Toleransi Kegagalan (Failover Otomatis)

### Tampilan Visual Slide
- **Protokol Health Check**:
  - Probe TCP aktif tiap 1.000 ms (`inter 1000`).
  - Ambang batas kematian: 2 kali gagal merespons berturut-turut (`fall 2`), terdeteksi di level HAProxy dalam ~2,3 detik.
  - Script pengujian otomatis Uji T3 mencatat durasi failover tuntas dalam **4,3 detik**.
- **Dynamic Tree Rebalancing**:
  - Saat Worker 2 dimatikan: Daftar runtuh dari `[1, 2, 3]` menjadi `[1, 3]`.
  - Porsi otomatis disesuaikan secara instan dari `33%-33%-34%` menjadi `50% - 50%`.
- **Option Redispatch**:
  - Request yang terjebak di tengah proses kematian kontainer otomatis dikirim ulang ke server sehat tanpa menimbulkan error HTTP 500 ke pengunjung.

### Naskah Penyampaian (Presenter)
> "Apa yang terjadi jika salah satu server tiba-tiba mati? HAProxy mengirimkan probe tiap satu detik. Ketika Worker 2 berhenti merespons sebanyak dua kali, status kegagalan terdeteksi di level HAProxy dalam 2,3 detik dan proses pengalihan beban tuntas tercatat 4,3 detik pada pengujian otomatis T3. Porsi beban dihitung ulang menjadi 50 persen ke Worker 1 dan 50 persen ke Worker 3. Fitur `option redispatch` memastikan tidak ada pengunjung yang menerima pesan error."

### Kaitan Materi Mata Kuliah OS
- **Keandalan Sistem (*Fault Tolerance*)**: Deteksi kegagalan proses, *state machine monitoring*, dan *graceful degradation*.

---

## Slide 08: Hasil Uji Empiris & Perbandingan Model Simulasi

### Tampilan Visual Slide
- **Tabel Hasil Pengujian Rubrik**:

| Pengujian | Skenario | Hasil Terukur | Keterangan Rubrik |
| :--- | :--- | :--- | :--- |
| **Uji T1** | Konektivitas & Latensi Antar-Kontainer | RTT 0,068 s.d. 0,071 ms | Memenuhi syarat rubrik (< 5 ms) |
| **Uji T2** | Pembagian Beban (5.000 Request) | 1.667 / 1.667 / 1.666 (0 gagal) | Round-Robin presisi matematis 33% |
| **Uji T3** | Failover Dinamis (30.000 Request) | 30.000 sukses, 0 gagal, deteksi 4,3s | Beban beralih ke 50%-50% tanpa drop |
| **Uji T4** | Pembatasan Stres CPU & Memori | CPU 46,8% (max 50%), RAM 77,8 MB | Cgroup clamp bekerja sempurna |

- **Perbandingan Dua Model Beban**:
  - **Simulasi Internal Presenter (Server-Side Burst)**: Menembak 10.000 s.d. 50.000 request pada laju 500-1.000 req/s via localhost `127.0.0.1:8080`. Menguji kapasitas ekstrem kernel, membuktikan isolasi CFS CPU throttling, dan zero-downtime failover di bawah beban jenuh.
  - **Simulasi Konkurensi Audiens (Pure Client-Side Async)**: Menggunakan loop fetch asinkronus langsung dari browser HP mahasiswa. Teruji empiris pada Uji T6 (100 request @ 200 req/s selesai 0 gagal, p50 18 ms, p95 35 ms) dan dihitung berdaya tampung teoritis hingga 4.000 req/s untuk 40 ponsel serentak.

### Naskah Penyampaian (Presenter)
> "Kami menguji sistem ini dengan dua pendekatan terukur. Pertama, simulasi internal dari panel presenter untuk menguji kapasitas ekstrem—hingga 50.000 request—membuktikan bahwa kuota cgroup berhasil menahan lonjakan tanpa membuat sistem operasi induk crash. Kedua, uji klien asinkronus mandiri dari browser yang terbukti tuntas tanpa kegagalan pada Uji T6 (p95 35 ms), dengan perhitungan kapasitas jaringan yang aman menyerap beban hingga 40 ponsel audiens secara paralel."

### Kaitan Materi Mata Kuliah OS
- **Evaluasi Kinerja Sistem**: Pengukuran *latency*, *throughput*, utilisasi sumber daya, dan pengujian keandalan berbasis metrik kuantitatif.

---

## Slide 09: Desain UI/UX & Interaktivitas Audiens

### Tampilan Visual Slide
- **Tiga Antarmuka Web Terintegrasi**:
  1. `dash.go4.my.id`: Dashboard visual satu layar (*single-viewport*, tanpa scroll), animasi SVG alur request, metrik CPU/RAM riil dari cgroup v2.
  2. `demo.go4.my.id`: Halaman audiens dengan Pure Client-Side Async Engine, pilihan laju kompak (`50 /s`, `100 /s`, `200 /s`, `400 /s`), serta kartu distribusi server personal.
  3. `kendali.go4.my.id`: Panel presenter dengan proteksi kode 6 digit, simulasi beban besar (hingga 50.000 req), dan modal QR Code fullscreen terpusat.
- **Standar Desain Ramah Proyektor & Mobile**:
  - Mode Terang (*Light Mode*) bertema *warm slate off-white* (`#f8fafc` dan teks `#0f172a`), berdaya kontras tinggi di ruang kelas tanpa menyilaukan mata.
  - Tampilan responsif mobile: Tombol aksi full-width, header progress bersih (angka vs badge status), dan tipografi Fira Sans / Fira Code offline.

### Naskah Penyampaian (Presenter)
> "Agar presentasi ini dapat dirasakan langsung oleh seluruh ruangan, kami membangun antarmuka web khusus. Dashboard proyektor dirancang pas satu layar tanpa scroll dengan mode terang kontras tinggi. Audiens dapat memindai QR code fullscreen di proyektor, lalu mengirim beban request dari ponsel masing-masing. Di layar HP mereka, akan langsung terlihat kartu distribusi round-robin personal yang mencatat berapa request yang masuk ke Server 1, 2, atau 3 secara real-time."

### Kaitan Materi Mata Kuliah OS
- **Human-Computer Interaction & Monitoring**: Desain visualisasi telemetri sistem operasi (*observability*), efisiensi *rendering pipeline*, dan komunikasi data real-time via event stream.

---

## Slide 10: Kesimpulan & Sesi Tanya Jawab

### Tampilan Visual Slide
- **Poin Kesimpulan**:
  1. Sistem operasi modern menyediakan kontrol sumber daya yang sangat kuat melalui cgroups v2 dan CFS.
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
1. Buka https://dash.go4.my.id di layar proyektor utama (pilih Mode Terang untuk proyektor LCD).
2. Buka https://kendali.go4.my.id di laptop presenter.
3. Klik tombol [Perbesar QR (Layar Penuh)] di panel kendali agar seluruh audiens memindai URL demo.
4. Audiens membuka https://demo.go4.my.id di ponsel masing-masing, memilih opsi laju (misal 200 /s), dan menekan [Kirim Beban].
5. Layar proyektor memperlihatkan animasi aliran request terbagi rata 33%-33%-34%, sementara ponsel audiens menampilkan live tally distribusi personalnya.
6. Presenter menekan tombol [Matikan Server 2] di panel kendali.
7. Amati dashboard: Server 2 berubah status menjadi MATI (deteksi HAProxy ~2,3s, visual dashboard terupdate dalam 2 s.d. 3 detik, konsisten dengan batas uji T3 4,3s). Porsi beban Server 1 & 3 otomatis naik menjadi 50% - 50%. Ponsel audiens yang menembak beban akan melihat request dialihkan ke Server 1 dan 3 dengan 0 request gagal.
8. Presenter menembakkan simulasi beban tinggi 10.000 request: angka request gagal tetap 0, dan metrik cgroup CPU/RAM tetap terkendali stabil.
9. Setelah 45 detik, fitur auto-heal menghidupkan kembali Server 2 dan porsi pulih ke 33%.
```

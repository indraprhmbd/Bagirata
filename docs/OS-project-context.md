# OS-project-context.md

Konteks proyek untuk AI agent. Sumber: Panduan Tugas Besar Mata Kuliah Sistem Operasi.

## 0. Aturan Pakai File Ini

- Runbook teknis akan dikirim terpisah oleh pengguna. Runbook adalah acuan langkah demi langkah. File ini adalah acuan konteks, rubrik, dan batasan resource.
- Jika runbook bertentangan dengan batasan resource di Bagian 5, jangan langsung eksekusi. Beri tahu pengguna konfliknya, lalu tunggu keputusan.
- Gaya output: bahasa Indonesia (istilah teknis dan command tetap Inggris), ringkas, tanpa emoji, tanpa em dash dan en dash. Untuk rentang gunakan "sampai" atau tanda hubung biasa (contoh: 4-5).

## 1. Ringkasan Tugas

- Tujuan: menguji pemahaman praktis konsep inti OS: manajemen proses, memori, penjadwalan, sistem berkas, jaringan, keamanan.
- Kelompok: 4-5 mahasiswa, panduan mengasumsikan 4-5 laptop pada satu LAN lokal (Wi-Fi tethering, hotspot HP, atau router lokal).
- Setiap kelompok memilih tepat satu dari 4 tema (Bagian 2).
- Judul proyek boleh berbeda dari contoh. Contoh judul hanya referensi.
- Format laporan, deadline, dan bobot nilai tidak disebut di panduan. Tanyakan ke pengguna jika dibutuhkan.

## 2. Empat Tema

| Tema | Topologi perangkat (panduan) | Fokus | Tools yang disarankan |
|---|---|---|---|
| A. Sistem Mini Kluster | 1 Master/Controller + 3-4 Worker | Komputasi terdistribusi atau kluster layanan (K8s ringan, Swarm, MPI, load balancing) | K3s, Docker Swarm, OpenMPI, MPICH, Slurm, HAProxy, GlusterFS/NFS |
| B. Mini Cloud Computing | 1 Controller/Orchestrator + 3-4 Hypervisor/Compute | Private cloud IaaS lokal, kelola VM/container terpusat | OpenNebula, Proxmox VE, LXD/LXD Cluster, MicroStack |
| C. Remastering Linux OS | 1 Build Workstation + 3-4 Target Testing | Custom distro (IoT gateway, forensik, server minimal, Edu-OS) dan portabilitas | Cubic, Archiso, LFS, live-build, Yocto/Buildroot, Ventoy |
| D. Keamanan OS | 1 Attacker + 1 Hardened Target + 1 Unhardened Target + 1-2 SIEM/Sniffer | Hardening dan simulasi Red Team vs Blue Team | AppArmor/SELinux, Lynis, Wazuh, Fail2ban, Auditd, iptables/UFW, Snort/Suricata, Metasploit/Nmap |

## 3. Spesifikasi Pengujian (Rubrik)

### Tema A: Mini Kluster

| No | Uji | Skenario | Metrik lulus |
|---|---|---|---|
| 1 | Konektivitas dan topologi | Ping sweep dan verifikasi heartbeat Master ke tiap Worker | Latency antar node (ms) tercatat; status node Ready di dashboard |
| 2 | Load balancing | Ribuan request HTTP via Apache Bench atau Locust ke IP load balancer | Request terdistribusi merata ke semua worker |
| 3 | Failover | Matikan paksa (cabut daya atau Wi-Fi) 1 worker saat sistem aktif | Layanan tetap jalan tanpa downtime total, beban dialihkan otomatis |
| 4 | Resource stress | Beban tinggi dengan stress-ng pada kluster | Kenaikan CPU dan RAM tercatat real-time di tiap node |

### Tema B: Mini Cloud

| No | Uji | Skenario | Metrik lulus |
|---|---|---|---|
| 1 | VM/Container provisioning | Buat VM/container dari Controller, terdistribusi ke Compute nodes | Terbuat cepat, status running |
| 2 | Resource quota | Batasi CPU dan RAM (misal 1 core, 1 GB) dari Controller | htop/lscpu di dalam VM sesuai konfigurasi persis |
| 3 | Virtual network dan port forwarding | Akses layanan web di VM dari laptop luar kelompok | Layanan bisa diakses lewat IP/port publik virtual |
| 4 | Live migration | Pindahkan VM aktif dari Hypervisor A ke B tanpa mematikan VM | Selesai tanpa kehilangan data (zero data loss) |

### Tema C: Remastering Linux

| No | Uji | Skenario | Metrik lulus |
|---|---|---|---|
| 1 | Bootability dan portability | Boot ISO kustom via Live USB/Ventoy di 4 laptop berbeda spesifikasi | Boot mulus tanpa kernel panic di minimal 3 dari 4 laptop |
| 2 | Driver dan periferal | Cek Wi-Fi, touchpad, USB, resolusi layar | Wi-Fi konek otomatis, input normal |
| 3 | Package integrity | Jalankan aplikasi/tools bawaan ISO | Semua jalan tanpa missing dependency atau error |
| 4 | Efisiensi RAM | Ukur RAM sesaat setelah boot (free -h) | RAM idle lebih ringan dari distro basis |

### Tema D: Keamanan OS

| No | Uji | Skenario | Metrik lulus |
|---|---|---|---|
| 1 | Security baseline audit | Lynis atau CIS Benchmark sebelum dan sesudah hardening | Hardening index naik signifikan |
| 2 | Brute force resistance | Hydra ke SSH dari Attacker | Fail2ban/PAM mendeteksi dan memblokir IP penyerang otomatis |
| 3 | Firewall dan port filtering | Nmap dari luar ke target ter-hardening | Hanya port layanan yang diizinkan (misal 80/443) terbuka |
| 4 | SIEM dan log monitoring | Picu aktivitas mencurigakan, periksa log/SIEM (Wazuh/Auditd) | Log akurat dengan timestamp, IP penyerang, dan memicu alert |

## 4. Contoh Judul (diringkas, 15 per tema)

- A: K3s microservices; Docker Swarm auto-scaling; OpenMPI perkalian matriks; HAProxy + Keepalived; GlusterFS; Spark standalone; MySQL master-slave HA; RabbitMQ/Kafka cluster; Celery + Redis; private registry + CI/CD; RabbitMQ HA 4 node; FRRouting/Quagga throughput; MongoDB/Cassandra; Scrapy-Cluster; BitTorrent tracker lokal.
- B: Proxmox VE cluster; LXD cluster; OpenNebula; MicroStack; web VM manager via Proxmox API; Nextcloud di atas Docker Swarm; LXD load balancer + auto-provisioning; live migration KVM/QEMU; PaaS Dokku/CapRover; backup Restic + NFS; monitoring Prometheus + Grafana; etcd key-value; DRP failover VM; Docker Compose overlay network; web hosting mandiri.
- C: EduOS Debian (Cubic); Ubuntu offline learning server (Docker, VS Code); Live-USB Archiso tools jaringan; distro ringan XFCE/LXDE; Python data science stack; Debian live kiosk; IoT Arduino/ESP32; data recovery kit (Ventoy); standardisasi lab kampus; portable web server Alpine/Debian; secure workstation (enkripsi + VPN); Debian headless server; live-CD forensik Arch; media server Kodi/Plex; Buildroot x86_64.
- D: SSH hardened vs unhardened (Hydra); Wazuh + Auditd; CIS + Lynis; UFW/iptables + Fail2ban anti port scan; PAM + SSH key; AppArmor/SELinux anti privilege escalation; Snort; hardening Nginx/Apache + security header; Metasploit FTP/Telnet + patching; LUKS/cryptsetup; honeypot Cowrie/Dionaea; sysctl anti SYN flood; ACL; 2FA SSH; Red vs Blue kernel outdated.

## 5. Batasan Resource Pengguna

- Resource: 1 VPS Ubuntu spek tiny. Tidak ada laptop tambahan yang bisa diakses agent (asumsi, konfirmasi ke pengguna).
- Spesifikasi VPS: ISI (vCPU, RAM, disk, versi Ubuntu, dukungan nested virtualization). Jika kosong, agent wajib mengecek lewat perintah di Bagian 7.
- Konsekuensi:
  - Topologi multi-laptop hanya bisa disimulasikan (container sebagai node). Ini harus dicatat jujur sebagai batasan di laporan.
  - Nested virtualization umumnya tidak tersedia di VPS murah, sehingga KVM, Proxmox, OpenNebula, MicroStack, dan live migration VM tidak realistis.
  - Hindari stack berat: Wazuh (butuh RAM besar), OpenStack, Spark, Kafka, Elasticsearch.
  - Build ISO butuh disk lega (perkiraan belasan GB) dan uji boot butuh perangkat fisik.
- Prinsip: gratis, apt-installable, footprint kecil, bisa direproduksi dengan satu repo dan satu file compose atau skrip.

## 6. Council: Saran Paling Mudah dan Murah

Skor 1 (buruk) sampai 5 (terbaik). Skor adalah penilaian perkiraan berdasarkan asumsi VPS tiny, bukan hasil benchmark.

| Tema | Penasihat Biaya | Penasihat Kemudahan | Penasihat Rubrik | Penasihat Risiko | Total |
|---|---|---|---|---|---|
| A. Mini Kluster (container + HAProxy) | 5 | 5 | 4 | 5 | 19 |
| D. Keamanan OS (varian ringan) | 4 | 3 | 4 | 3 | 14 |
| C. Remastering Linux | 4 | 3 | 2 | 3 | 12 |
| B. Mini Cloud | 2 | 1 | 2 | 1 | 6 |

Catatan tiap penasihat:

- Biaya: Tema A hanya butuh Docker, HAProxy, nginx, Apache Bench, stress-ng, semuanya gratis dan ringan (puluhan MB). Tema B menuntut nested virtualization atau VPS tambahan berbayar.
- Kemudahan: Tema A cukup satu file docker-compose dan satu file haproxy.cfg. Tema D butuh banyak konfigurasi yang rawan salah (PAM, SSH, firewall). Tema C butuh waktu build panjang.
- Rubrik: Keempat uji Tema A (konektivitas, load balancing, failover, stress) bisa dibuktikan penuh dengan container. Tema C menuntut boot di 4 laptop fisik. Tema B menuntut live migration antar hypervisor, yang tidak masuk akal di 1 VPS tiny.
- Risiko: Tema A hampir tanpa risiko lockout. Tema D berisiko mengunci akses SSH ke VPS dan menyentuh aturan penyedia VPS soal port scan dan brute force. Tema B dan C berisiko gagal di tengah jalan karena disk, RAM, atau virtualisasi.

Putusan council: pilih Tema A dengan varian ringan. Cadangan: Tema D varian ringan. Hindari Tema B.

### 6.1 Rekomendasi Tema A (varian ringan)

Contoh judul: "Perancangan Web Server Load Balancing dan Failover Otomatis Berbasis HAProxy pada Mini Kluster Container 4 Node". Judul final ditentukan pengguna.

Arsitektur:

- 1 container haproxy sebagai Master/Controller dan load balancer, 3 container worker (nginx atau app kecil yang mencetak hostname). Tambah worker ke-4 hanya jika RAM cukup.
- Satu jaringan bridge Docker khusus sebagai LAN simulasi.
- Dashboard status: halaman statistik HAProxy (status UP/DOWN setara "Ready") plus healthcheck pada compose. Tidak perlu Portainer atau Netdata.

Pemetaan uji:

| Uji | Cara dengan container |
|---|---|
| 1 Konektivitas | Ping sweep atau nmap -sn pada subnet bridge, ukur latency dengan ping, heartbeat dari health check HAProxy |
| 2 Load balancing | Apache Bench dengan beban sedang (misal 5000 request, concurrency 20), buktikan sebaran dari hitungan hostname di respons dan session count di stats HAProxy |
| 3 Failover | docker kill pada satu worker saat ab berjalan, atau docker network disconnect sebagai pengganti cabut Wi-Fi. Gunakan opsi health check cepat, retries, dan redispatch di HAProxy agar request gagal minimal |
| 4 Stress | stress-ng di dalam worker dengan batas kecil dan timeout (misal 1 CPU worker, 100 MB VM, 60 detik), batasi dengan cpus dan mem_limit, catat docker stats ke CSV |

Catatan penting:

- Tulis di laporan bahwa node adalah container pada satu host (topologi tervirtualisasi), dan konfirmasi ke dosen bahwa simulasi diterima.
- Jika RAM minimal 2 GB, opsi naik kelas: k3d (K3s di dalam Docker) agar status node Ready terbaca via kubectl get nodes.
- Jika nanti ada laptop atau VPS tambahan, konfigurasi HAProxy yang sama bisa dipakai dengan node nyata.

### 6.2 Cadangan Tema D (varian ringan)

- Gunakan Lynis, UFW, Fail2ban, auditd, Nmap, Hydra. Ganti Wazuh dengan auditd + journald + alert sederhana dari Fail2ban.
- Attacker, hardened target, dan unhardened target dijalankan sebagai container sistem (LXD atau Docker dengan NET_ADMIN) di jaringan bridge privat.
- Serangan hanya ke loopback atau bridge privat. Jangan pernah scan atau brute force IP pihak ketiga. Cek kebijakan penggunaan penyedia VPS.
- Jangan menghardening SSH host VPS tanpa sesi cadangan dan rencana rollback.

## 7. Aturan Operasi untuk Agent

1. Baca runbook lebih dulu, lalu cocokkan dengan file ini.
2. Cek lingkungan sebelum instalasi apa pun: `nproc; free -m; df -h; lsb_release -a; systemd-detect-virt; egrep -c '(vmx|svm)' /proc/cpuinfo`. Laporkan hasilnya ke pengguna.
3. Jika RAM 1 GB atau kurang, usulkan swap 1-2 GB dan minta persetujuan sebelum membuatnya.
4. Minta konfirmasi sebelum aksi destruktif atau berisiko: rm -rf, reboot, mengubah SSH config, mengaktifkan firewall host. Sebelum mengaktifkan firewall host, pastikan port SSH sudah diizinkan dan ada sesi SSH kedua yang terbuka.
5. Semua uji beban memakai batas dan timeout. Tiga hal yang dijaga: RAM tidak habis (OOM), CPU tidak 100 persen terlalu lama (VPS shared), disk tidak penuh.
6. Simpan semua konfigurasi dalam satu repo (compose, haproxy.cfg, skrip uji) dan buat skrip idempotent.
7. Kumpulkan bukti per uji ke folder `evidence/`: command, output, timestamp, metrik. Untuk laporan, catat juga tangkapan layar jika memungkinkan.
8. Jika ada ketidakpastian soal rubrik atau persyaratan dosen, tanyakan ke pengguna, jangan berasumsi.

## 8. Isian yang Belum Diketahui

- Spesifikasi VPS: ISI
- Tema dan judul final: ISI (default usulan: Tema A, Bagian 6.1)
- Persetujuan dosen atas topologi simulasi: ISI
- Format laporan dan deadline: ISI
- Runbook: akan dikirim pengguna

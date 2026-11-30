# 0001 - Arsitektur Mini Kluster Load Balancing dan Failover

- Tanggal: 30 Nov 2026
- Status: accepted
- Tema: A (Sistem Mini Kluster), varian ringan
- Host target: Ubuntu Server (2 vCPU, 2 GB RAM)

## 1. Konteks

Tugas Besar Sistem Operasi meminta satu dari empat tema. Batasan nyata: hanya satu VPS
Ubuntu tiny, tanpa laptop tambahan, dan tanpa nested virtualization (host sendiri
berjalan di atas KVM). Tema B (mini cloud) dan Tema C (remastering) tidak realistis di
batas tersebut.

Council pada `OS-project-context.md` memberi Tema A skor tertinggi (biaya, kemudahan,
rubrik, risiko). Keputusan: Tema A dengan topologi node berbentuk container.

## 2. Fakta host hasil pengukuran

| Item | Nilai |
| :--- | :--- |
| Host | Ubuntu Server (2 vCPU, 2 GB RAM) |
| OS | Ubuntu 24.04.5 LTS, kernel 6.8, cgroup v2 |
| vCPU / RAM | 2 / 1935 MB total, 1114 MB available saat pengukuran |
| Swap | 5003 MB, terpakai 82 MB |
| Disk | 20 GB bebas |
| Virtualisasi | kvm, tanpa nested virt |
| Runtime | Podman 4.9.3 (tidak ada Docker, tidak ada podman-compose) |
| sudo | passwordless |
| Port terpakai | 22 (SSH) |
| UFW | aktif |

## 3. Keputusan

### 3.1 Rootful podman

Stack OS dijalankan sebagai `sudo podman` (rootful).

Alasan:
- Bridge network rootful tersedia penuh, tiap node punya IP sendiri sehingga uji ping
  antar node nyata dan bisa diukur.
- Limit `--cpus` dan `--memory` berlaku penuh lewat cgroup v2.
- Menghindari keterbatasan networking rootless Podman 4.9.
- Layanan 9Router tetap rootless dan tidak disentuh.

Konsekuensi: container berjalan sebagai root di host. Host ini khusus eksperimen, tidak
ada data produksi.

### 3.2 Skrip, bukan podman-compose

`podman-compose` tidak terpasang dan bukan paket resmi yang stabil. Diganti satu skrip
idempoten `scripts/stack.sh` dengan subcommand `up`, `down`, `status`, `reset`.

### 3.3 Tanpa paket host baru

Semua tool uji dijalankan dari container sekali pakai (`alpine` + `apk add
apache2-utils`) dengan `--network host`. Host tidak diubah selain penambahan image dan
container. Firewall dan konfigurasi SSH host tidak disentuh.

### 3.4 Tanpa port publik

| Layanan | Bind | Port |
| :--- | :--- | :--- |
| HAProxy HTTP | `127.0.0.1` | 8080 |
| HAProxy stats | `127.0.0.1` | 8404 |

Akses dari laptop memakai SSH tunnel. Aturan "tidak ada port publik baru" tetap dipatuhi.

## 4. Topologi

```mermaid
flowchart TB
    subgraph Win["Laptop (Windows)"]
        SSHT["ssh -L 8080 -L 8404"]
    end
    subgraph Host["Ubuntu Server 24.04 (Rootful Podman)"]
        subgraph Net["bridge osnet 10.89.0.0/24"]
            LB["lb: haproxy 2.9-alpine<br/>10.89.0.10<br/>roundrobin, httpchk, retries 3, redispatch"]
            W1["worker1<br/>10.89.0.11<br/>alpine + httpd"]
            W2["worker2<br/>10.89.0.12"]
            W3["worker3<br/>10.89.0.13"]
        end
    end
    SSHT --> LB
    LB --> W1
    LB --> W2
    LB --> W3
```

Pemetaan peran panduan ke implementasi:

| Peran panduan | Implementasi |
| :--- | :--- |
| Master/Controller | container `lb` (HAProxy) |
| Worker | container `worker1`, `worker2`, `worker3` |
| LAN lokal | bridge network `osnet` |
| Dashboard status node | halaman stats HAProxy di `127.0.0.1:8404` |

## 5. Konfigurasi kunci

- `balance roundrobin` untuk sebaran merata.
- `option httpchk GET /` + `http-check expect status 200` sebagai heartbeat.
- `default-server inter 1s fall 2 rise 2` agar deteksi mati sekitar 2 sampai 3 detik.
- `retries 3` + `option redispatch 1` + `retry-on all-retryable-errors` agar request yang menabrak atau sedang in-flight pada node mati otomatis dialihkan tanpa error 504.
- Limit per node: 0,5 CPU dan 128 MB RAM.

## 6. Batasan yang diakui

1. Node adalah container pada satu host, bukan empat perangkat fisik. Ini topologi
   tervirtualisasi dan wajib ditulis di laporan.
2. RTT antar node sangat kecil karena berbagi satu kernel host. Angka bukan acuan LAN
   fisik.
3. Failover disimulasikan dengan `podman pause`, bukan pencabutan Wi-Fi atau daya.
4. Bentuk simulasi ini perlu dikonfirmasi ke dosen.

## 7. Alternatif yang ditolak

| Alternatif | Alasan ditolak |
| :--- | :--- |
| k3d / K3s | Butuh RAM lebih besar, lebih banyak komponen, tidak menambah nilai rubrik |
| Tema B (Proxmox, OpenNebula, LXD cluster) | Butuh nested virt atau VPS tambahan, live migration tidak realistis |
| Tema C (remastering ISO) | Butuh belasan GB disk dan uji boot 4 laptop fisik |
| Tema D (hardening) | Rawan lockout SSH, menyentuh kebijakan penyedia soal brute force |
| Docker Compose | Docker tidak terpasang, menambah runtime kedua di host |

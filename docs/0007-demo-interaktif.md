# 0007 - Demo Interaktif untuk Presentasi

- Tanggal: 30 Nov 2026
- Status: accepted
- Tujuan: audiens dapat mengirim beban dan mematikan server dari browser, lalu melihat efeknya langsung
- Domain: `demo.go4.my.id` untuk audiens, `kendali.go4.my.id` untuk panel presenter

## 1. Keputusan yang sudah dikunci

| Hal | Keputusan |
| :--- | :--- |
| Tombol matikan server | boleh untuk audiens, tetapi wajib kode 6 digit dari presenter |
| Kode | berlaku 10 menit, bisa dicabut, ditukar menjadi cookie HttpOnly |
| Domain | `demo.go4.my.id` publik, `kendali.go4.my.id` di belakang Cloudflare Access |
| QR code | dipakai, library kecil di-vendor lokal |
| Batas request | 1 sampai 1000 per aksi, 20 worker, pacing 50 sampai 400 per detik |
| Pemulihan | auto unpause 45 detik, maksimal 1 node mati bersamaan |
| Port publik baru | tidak ada, semua lewat Cloudflare Tunnel yang sudah ada |

## 2. Prinsip

1. Browser tidak pernah bicara langsung ke Podman atau socket HAProxy.
2. Halaman publik hanya mengirim beban. Tindakan mematikan server butuh kode.
3. Setiap aksi punya batas atas, batas laju, dan waktu pulih.
4. Kalau layanan kendali mati, stack dan dashboard tetap hidup.
5. Satu sumber angka. Dashboard 8090 tetap menjadi sampler utama.

## 3. Arsitektur

```
HP audiens / HP presenter
          |
     Cloudflare (rate limit, Access untuk kendali)
          |
     cloudflared (sudah aktif)
          |
   +------+------------------------------+
   |                                     |
127.0.0.1:8090                       127.0.0.1:8091
os-dashboard (read-only)             os-demo (kendali)
   |                                     |
   | sampler CSV + cgroup                |-- baca state dari 8090
   |                                     |-- generator request ke 8080
   |                                     |-- podman pause/unpause
   |                                     |-- SSE ke browser
   |                                     |-- audit JSONL
   +-------------------------------------+
```

| Layanan | Port | User | Boleh menulis | Peran |
| :--- | :--- | :--- | :--- | :--- |
| `os-dashboard` | 8090 | root | tidak | sumber angka, proyektor |
| `os-demo` (demo) | 8091 | root | ya, terbatas | audiens, generator, SSE |
| `os-demo` (kendali) | 8092 | root | ya | presenter, kode kelas, pause worker |

`os-demo` membaca `/api/state` dari 8090 tiap 500 ms. Tidak ada sampler kedua, sehingga angka di layar audiens dan proyektor selalu sama.

## 4. API

### 4.1 Tulis

```
POST /api/act
Header: X-Demo-Token, Content-Type: application/json
Body:   {"action":"load","count":100,"pace":250}
        {"action":"pause","server":2}
        {"action":"resume","server":2}
        {"action":"resume_all"}
        {"action":"cancel","job":"<id>"}
```

| Aksi | Validasi | Efek |
| :--- | :--- | :--- |
| `load` | audiens: count 1 sampai 1000, pace 50 sampai 400; presenter: count hingga 50.000 atau durasi hingga 180 detik, pace hingga 1000 | masuk antrean, generator jalan |
| `pause` | server 1 sampai 3, maksimal 1 node mati | `podman pause workerN` |
| `resume` | server 1 sampai 3 | `podman unpause workerN` |
| `resume_all` | tanpa argumen | pulihkan semua node |
| `cancel` | job milik sesi itu | hentikan job |

Yang tidak pernah diterima: string perintah, nama container bebas, path, URL, atau angka di luar rentang.

### 4.2 Baca

| Endpoint | Isi |
| :--- | :--- |
| `GET /api/state` | snapshot untuk fallback polling |
| `GET /api/stream` | SSE, state dan progres job |
| `GET /api/job/<id>` | status satu job |
| `GET /healthz` | health check systemd dan tunnel |
| `GET /` | halaman audiens |
| `GET /kendali` | halaman presenter |

### 4.3 Kode presenter

| Endpoint | Isi |
| :--- | :--- |
| `POST /api/code` | buat kode 6 digit baru, hanya dari localhost atau Access |
| `POST /api/unlock` | tukar kode menjadi cookie HttpOnly |
| `POST /api/lock` | cabut cookie dan kode |

Kode disimpan di memori, tidak di disk dan tidak di log. Kode baru membatalkan kode lama.

## 5. Batas laju

Host sudah terbukti menangani 3.700 request per detik. Masalahnya bukan satu aksi 1000, tetapi 30 orang menekan 1000 bersamaan.

| Lapis | Batas | Perilaku |
| :--- | :--- | :--- |
| Cloudflare | `/api/act` 30 per menit per IP, blok 60 detik | 429 dari edge |
| Sesi | 1 job aktif, 3 job per menit | 429 dengan `Retry-After` |
| IP aplikasi | 60 aksi per menit | longgar karena kampus memakai NAT |
| Global | 1 job jalan, antrean 4 | 429 "antrean penuh" |
| Generator | 20 worker, 64 request in-flight | antrean terbatas |
| Token bucket | 600 request per detik | pacing otomatis |
| Cooldown | 2 detik antar burst, 10 detik antar pause | tombol disabled |

Pembatas utama adalah sesi dan global, bukan IP. Satu kelas di balik NAT akan terblokir semua kalau memakai batas IP ketat.

Pacing: 1000 request disebar sekitar 4 detik, bukan sekaligus. Tujuannya agar mata sempat melihat titik bergerak dan angka naik.

## 6. Generator request

1. `ThreadPoolExecutor` 20 worker, tiap request memakai koneksi baru (`Connection: close`).
2. Keep-alive tidak dipakai. Uji sebelumnya membuktikan keep-alive ke node yang dibekukan menghasilkan 13 kegagalan, sedangkan tanpa keep-alive tetap 0.
3. Deadline 30 detik, job ditandai `timeout` bila lewat.
4. Metrik per job: terkirim, sukses, gagal, p50, p95, durasi.
5. Kegagalan dilaporkan jujur lewat toast, tidak disembunyikan.
6. Satu job per sesi, idempotency key mencegah klik ganda.

## 7. Kendali server

| Aturan | Nilai |
| :--- | :--- |
| Maksimal node mati | 1 (presenter bisa 2, tidak pernah 3) |
| Auto unpause | 45 detik |
| Pemulihan saat start | `resume_all` |
| Penolakan | aksi yang membuat 0 node UP ditolak 409 |
| Eksekusi | `subprocess.run(["podman","pause","worker2"], timeout=10)` tanpa shell |
| Audit | `/var/log/os-demo/actions.jsonl` |

Aksi opsional untuk menjelaskan konsep:

| Tombol | Perintah | Yang terlihat |
| :--- | :--- | :--- |
| Matikan server | `podman pause` | CPU dan RAM beku, pemeriksaan gagal, kartu merah |
| Alihkan trafik | HAProxy `set server be_workers/w2 state maint` | keluar dari rotasi tanpa proses mati |
| Kembalikan | `ready` atau `unpause` | masuk lagi setelah 2 pemeriksaan |

## 8. Keamanan

Membuka tombol pause ke publik berarti siapa pun bisa mematikan server demo berulang kali. Rate limit saja tidak cukup. Karena itu kode 6 digit menjadi syarat.

1. Halaman publik tanpa kode hanya boleh `load`, `cancel`, dan baca state.
2. Tombol pause disembunyikan, bukan hanya dinonaktifkan.
3. `kendali.go4.my.id` di belakang Cloudflare Access dengan email presenter.
4. Kode 6 digit tampil di proyektor, berlaku 10 menit, ditukar menjadi cookie HttpOnly bertanda tangan.
5. Layanan hanya bind `127.0.0.1`, hanya cloudflared yang bisa menghubungi.
6. Header `CF-Connecting-IP` dipercaya karena asal koneksi localhost.
7. Semua POST wajib JSON, cek `Origin`, dan token `X-Demo-Token`.
8. Cookie `HttpOnly`, `SameSite=Lax`, `Secure` saat HTTPS.
9. Batas body 4 KB, timeout baca 5 detik, tanpa unggah file.
10. Podman socket tidak pernah diekspos. Argumen perintah tetap, tanpa shell.
11. Unit systemd memakai `NoNewPrivileges`, `PrivateTmp`, `ProtectHome`, `ProtectSystem=strict`.
12. Kode dan token tidak masuk repo, tidak masuk log, dirotasi tiap restart.
13. Kalau terjadi abuse, matikan rute `demo` di Cloudflare. Stack tetap hidup.

## 9. Tampilan

Mobile-first, satu kolom di ponsel, dua kolom di laptop.

```
+--------------------------------------------------+
| Demo kluster        [langsung]  [QR] [kode kelas]|
+--------------------------------------------------+
|  [ 10 request ] [ 100 request ] [ 1000 request ] |
|  custom: [ 250 ] request   [ Kirim ]             |
|  progres: 340 / 1000   p95 12 ms   gagal 0       |
+--------------------------------------------------+
|  Server 1  HIDUP   [ Matikan ]                   |
|  Server 2  HIDUP   [ Matikan ]                   |
|  Server 3  HIDUP   [ Matikan ]                   |
+--------------------------------------------------+
|  visual alur request                             |
+--------------------------------------------------+
```

1. Tombol minimal 56 px, jarak 12 px, nyaman untuk jempol.
2. Saat job jalan, tombol berubah menjadi progress dan tidak bisa ditekan.
3. Angka memakai Fira Code, animasi singkat.
4. Toast 3 detik, maksimal 3 antre, `aria-live="polite"`, di bawah pada ponsel.
5. Contoh toast: "1.000 request terkirim, 0 gagal", "Antrean penuh, coba lagi 8 detik", "Server 2 dimatikan, trafik dialihkan".
6. `prefers-reduced-motion` mematikan titik, menyisakan angka dan progress.
7. Tombol berlabel teks, bukan ikon saja. Tanpa emoji.
8. QR ke URL demo ditampilkan di slide.

Visual titik memakai rasio dinamis yang ditulis di legenda, misal "1 titik = 20 request". Jujur dan tetap dramatis.

## 10. Pembaruan langsung

| Pilihan | Keputusan |
| :--- | :--- |
| Protokol | SSE, bukan WebSocket |
| Frekuensi | 500 ms untuk progres, 1 detik untuk state kluster |
| Heartbeat | 15 detik |
| Fallback | setelah 3 gagal pindah ke polling 1 detik dan tampilkan banner |
| Data basi | umur state lebih dari 5 detik memunculkan banner kuning |

## 11. Mode gagal

| Kejadian | Perilaku |
| :--- | :--- |
| `podman` error | 503, toast, audit, tidak crash |
| HAProxy mati | state UNKNOWN, banner, tombol load nonaktif |
| Antrean penuh | 429 dan sisa waktu tunggu |
| Service restart saat node paused | `resume_all` otomatis |
| Tunnel putus | halaman lokal tetap jalan lewat SSH tunnel |
| Dua job bersamaan | yang kedua ditolak |
| Browser tidur | SSE reconnect, state disegarkan penuh |

## 12. Rencana uji

1. Unit: validasi angka, token bucket, allowlist, idempotency.
2. Integrasi: 1000 request, `stot` naik tepat 1000, 0 gagal, sekitar 4 detik.
3. Chaos: pause di tengah burst, 0 gagal, p95 naik, deteksi DOWN sekitar 4 detik.
4. Abuse: 100 aksi per menit, 429 setelah ambang, audit log cocok.
5. Pemulihan: matikan service saat node paused, start ulang, node hidup sendiri.
6. Soak: 10 burst 1000, RSS Python stabil, thread tidak naik.
7. Aksesibilitas: keyboard, lebar 320 px, kontras, reduced motion.
8. Bukti: screenshot desktop dan ponsel, video 30 detik sebagai cadangan.

## 13. Tahapan

| Tahap | Isi | Perkiraan |
| :--- | :--- | :--- |
| P0 | kerangka `os-demo`, config, audit, health, systemd | 1 sampai 2 jam |
| P1 | generator, antrean, batas laju | 2 sampai 3 jam |
| P2 | pause, resume, watchdog, kode presenter | 2 jam |
| P3 | UI mobile, toast, SSE, QR | 3 jam |
| P4 | uji, tunnel, dokumentasi, bukti | 1 sampai 2 jam |

## 14. File

```
os-cluster/demo/
  server.py
  limiter.py
  generator.py
  actions.py
  audit.py
  static/index.html
  static/presenter.html
  static/app.js
  static/style.css
  static/qrcode.min.js
  os-demo.service
```

## 15. Konsekuensi

1. Dua proses baru harus dipantau. `os-demo` mati tidak mematikan demo, hanya tombol yang berhenti.
2. Kode 6 digit bisa dilihat siapa pun di ruangan. Ini disengaja, karena tujuannya membatasi internet, bukan orang di kelas.
3. Kode yang tampil di proyektor harus dicabut setelah presentasi.
4. Rate limit Cloudflare dan Access tidak terlihat di repo, jadi harus dicatat di laporan.
5. Semua aksi tercatat di audit, termasuk IP asli dari Cloudflare.

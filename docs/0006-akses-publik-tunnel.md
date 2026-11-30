# 0006 - Akses Publik via Cloudflare Tunnel

- Tanggal: 30 Nov 2026
- Status: active
- Domain: `go4.my.id`
- Host: `vps-ai`

## 1. Keputusan

Akses publik memakai Cloudflare Tunnel, bukan membuka port di UFW. Prinsipnya: tidak ada
port masuk yang terbuka di host, semua trafik keluar lewat koneksi QUIC ke Cloudflare.

| Endpoint | Target lokal | Akses | Alasan |
| :--- | :--- | :--- | :--- |
| `os.go4.my.id` | `127.0.0.1:8080` | publik | layanan yang diuji, harus bisa diakses dari internet |
| `dash.go4.my.id` | `127.0.0.1:8090` | Cloudflare Access | dashboard memperlihatkan topologi internal |
| `stats.go4.my.id` | `127.0.0.1:8404` | Access + basic auth | stats membocorkan IP node dan pola trafik |
| `demo.go4.my.id` | `127.0.0.1:8091` | publik | halaman interaktif audiens (kirim beban, buka kendali via kode) |
| `kendali.go4.my.id` | `127.0.0.1:8092` | Cloudflare Access | panel kendali presenter (kode 6 digit, tombol matikan, QR) |

SSH tidak pernah diekspos. Tetap lewat alias SSH.

## 2. Komponen di host

| Item | Nilai |
| :--- | :--- |
| Binary | `/usr/local/bin/cloudflared` versi 2026.10.7 |
| Token | `/etc/cloudflared/token`, permission 600, milik root |
| Unit | `/etc/systemd/system/cloudflared-os.service` |
| Mode | remotely managed, ingress diatur di Zero Trust |
| Status | `active`, `enabled` |
| Lokasi edge | sin02, sin08, sin18 |

Host sengaja tidak punya `config.yml`. Pada mode token, konfigurasi ingress berada di
Cloudflare, sehingga perubahan hostname tidak perlu menyentuh server.

## 3. Konfigurasi ingress yang harus diisi di Zero Trust

Zero Trust, Networks, Tunnels, pilih tunnel `os-cluster` (atau sesuai nama yang kamu buat),
tab Public Hostname, tambahkan tiga baris:

| Subdomain | Domain | Path | Type | URL |
| :--- | :--- | :--- | :--- | :--- |
| `os` | `go4.my.id` | kosong | HTTP | `127.0.0.1:8080` |
| `dash` | `go4.my.id` | kosong | HTTP | `127.0.0.1:8090` |
| `stats` | `go4.my.id` | kosong | HTTP | `127.0.0.1:8404` |
| `demo` | `go4.my.id` | kosong | HTTP | `127.0.0.1:8091` |
| `kendali` | `go4.my.id` | kosong | HTTP | `127.0.0.1:8092` |

Catatan: `cloudflared` berjalan langsung di host, jadi `127.0.0.1` menunjuk ke host, bukan
ke container.

## 4. Pengamanan berlapis

### 4.1 Stats HAProxy

- Port 8404 sekarang memakai basic auth: user `admin`, password acak 16 karakter yang
  tercatat di `haproxy/haproxy.cfg` (ganti sebelum laporan final).
- Port 8405 adalah frontend stats kedua tanpa auth, hanya di-bind ke `127.0.0.1` dan tidak
  pernah diekspos tunnel. Dipakai dashboard dan skrip uji.

### 4.2 Dashboard

Read-only, tidak punya endpoint tulis. Tetap disarankan di belakang Cloudflare Access
supaya topologi internal tidak terbaca publik.

### 4.3 Layanan publik

Untuk `os.go4.my.id`, pasang aturan rate limiting Cloudflare (misal 60 request per menit
per IP) agar demo tidak menjadi sasaran bot atau load liar.

### 4.4 Token

Token tunnel setara kunci kontrol tunnel. Token ini pernah tampil di chat, sehingga
disarankan rotate setelah demo: Zero Trust, Tunnels, pilih tunnel, Refresh token, lalu
perbarui `/etc/cloudflared/token` dan `systemctl restart cloudflared-os`.

## 5. Verifikasi

Dari host:

```bash
systemctl is-active cloudflared-os
sudo journalctl -u cloudflared-os -n 30 --no-pager | grep 'Registered tunnel connection'
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8404/            # 401
curl -s -o /dev/null -w '%{http_code}\n' -u admin:<password> http://127.0.0.1:8404/   # 200
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8405/            # 200
```

Dari luar:

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://os.go4.my.id/
curl -s -o /dev/null -w '%{http_code}\n' https://dash.go4.my.id/
curl -s -o /dev/null -w '%{http_code}\n' https://stats.go4.my.id/          # 401 sebelum auth
```

## 6. Troubleshooting

| Gejala | Penyebab | Tindakan |
| :--- | :--- | :--- |
| HTTP 503 dari cloudflared | belum ada ingress rule | tambah Public Hostname di Zero Trust |
| HTTP 1033 | tunnel tidak terhubung | `systemctl status cloudflared-os`, cek log |
| HTTP 502 | service lokal mati | cek `podman ps`, `systemctl status os-dashboard` |
| 401 di stats | basic auth aktif | kirim kredensial, ini perilaku benar |
| DNS belum ada | record belum dibuat | membuat Public Hostname otomatis membuat CNAME ke tunnel |
| Warning `ping_group_range` | fitur ICMP proxy cloudflared | tidak mempengaruhi HTTP, abaikan |

## 7. Batasan

1. Dashboard dan stats tetap bisa diakses lewat localhost tanpa Access. Access hanya
   melindungi jalur publik.
2. Rate limiting dan Access dikonfigurasi di Cloudflare, bukan di repo, sehingga tidak
   terlihat di audit kode. Catat pengaturannya di laporan.
3. Tunnel adalah single point of failure untuk akses publik. Jika cloudflared mati,
   layanan tetap hidup di host tetapi tidak bisa diakses dari internet.

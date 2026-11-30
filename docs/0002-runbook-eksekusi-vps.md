# 0002 - Runbook Eksekusi Stack Mini Kluster di VPS

- Tanggal: 30 Nov 2026
- Status: active
- Acuan konteks: `docs/0001-arsitektur-mini-kluster.md`

Semua perintah dijalankan dari root repositori lokal, memakai alias SSH target server
(misal: `vps-server` atau `user@ip-vps`). Pastikan alias SSH sudah terkonfigurasi.

## 1. Cek host sebelum apa pun

```bash
ssh -o BatchMode=yes vps-server "free -m; df -h /; nproc; podman --version; sudo -n true && echo sudo-ok"
```

Ambang aman: `MemAvailable` di atas 700 MB, disk bebas di atas 6 GB.

## 2. Deploy repo ke host

```bash
scp -r os-cluster vps-server:/tmp/os-cluster
ssh vps-server "sudo install -d -o root -g root /srv/os-cluster; sudo cp -r /tmp/os-cluster/. /srv/os-cluster/; sudo chmod +x /srv/os-cluster/scripts/*.sh; rm -rf /tmp/os-cluster"
```

## 3. Nyalakan stack

```bash
ssh vps-server "sudo bash /srv/os-cluster/scripts/stack.sh up"
ssh vps-server "sudo bash /srv/os-cluster/scripts/stack.sh status"
```

## 4. Verifikasi cepat

```bash
ssh vps-server "curl -s http://127.0.0.1:8080/; echo; curl -s 'http://127.0.0.1:8404/;csv' | cut -d, -f1,2,18"
ssh vps-server "sudo podman stats --no-stream --format '{{.Name}},{{.CPUPerc}},{{.MemUsage}}'"
```

## 5. Akses dashboard dari laptop

```bash
ssh -N -L 18404:127.0.0.1:8404 -L 18080:127.0.0.1:8080 -L 18090:127.0.0.1:8090 vps-server
```

Lalu buka `http://127.0.0.1:18404/` untuk stats, `http://127.0.0.1:18080/` untuk
layanan, dan `http://127.0.0.1:18090/` untuk dashboard visual. Jangan menutup jendela SSH
selama demo.

Port lokal 8080 sering sudah dipakai aplikasi lain di Windows, jadi dipakai 18080, 18404,
dan 18090. Cek dengan `Get-NetTCPConnection -LocalPort 8080 -State Listen`.

### 5.1 Dashboard visual

Unit systemd, sudah aktif dan otomatis hidup setelah reboot:

```bash
ssh vps-server "systemctl status os-dashboard --no-pager | head -5"
ssh vps-server "sudo systemctl restart os-dashboard"
ssh vps-server "sudo journalctl -u os-dashboard -n 20 --no-pager"
```

Sumber data: CSV HAProxy dan cgroup v2 container. Read-only. Rincian ada di
`docs/0005-dashboard-visual.md`.

## 6. Uji per rubrik

```bash
ssh vps-server "sudo bash /srv/os-cluster/scripts/t1-connectivity.sh"
ssh vps-server "sudo bash /srv/os-cluster/scripts/t2-loadbalancing.sh"
ssh vps-server "sudo bash /srv/os-cluster/scripts/t3-failover.sh"
ssh vps-server "sudo bash /srv/os-cluster/scripts/t4-stress.sh"
```

Tiap skrip menulis ke `/srv/os-cluster/evidence/TN-nama/` berupa `command.txt`,
`output.txt`, dan CSV metrik.

## 7. Tarik bukti ke laptop

```bash
scp -r vps-server:/srv/os-cluster/evidence ./evidence
```

## 8. Matikan dan bersihkan

```bash
ssh vps-server "sudo bash /srv/os-cluster/scripts/stack.sh down"
# hapus total termasuk network dan image (minta konfirmasi dulu)
ssh vps-server "sudo bash /srv/os-cluster/scripts/stack.sh reset"
```

## 9. Troubleshooting

| Gejala | Penyebab umum | Tindakan |
| :--- | :--- | :--- |
| `network osnet already exists` | sisa run sebelumnya | `stack.sh down` lalu `up`, atau pakai subnet lain |
| Semua server DOWN di stats | config haproxy salah / worker belum siap | `sudo podman logs lb`, `sudo podman logs worker1` |
| `curl` 503 | tidak ada backend hidup | cek `podman ps`, health check gagal karena worker crash |
| Stats tidak bisa dibuka | tunnel belum jalan | ulangi langkah 5 |
| `address already in use` | port 8080/8404 dipakai proses lain | cek `ss -ltnp`, ganti port di `stack.sh` |
| Container OOM exit 137 | limit RAM terlalu kecil | naikkan `--memory` worker, catat sebagai temuan |

## 10. Akses publik via Cloudflare Tunnel

```bash
ssh vps-server "systemctl is-active cloudflared-os"
ssh vps-server "sudo journalctl -u cloudflared-os -n 20 --no-pager"
```

Ingress diatur di Zero Trust (mode token), bukan di host. Pemetaan:

| Hostname | Target |
| :--- | :--- |
| `os.go4.my.id` | `127.0.0.1:8080` |
| `dash.go4.my.id` | `127.0.0.1:8090` |
| `stats.go4.my.id` | `127.0.0.1:8404` (basic auth) |
| `demo.go4.my.id` | `127.0.0.1:8091` (demo publik) |
| `kendali.go4.my.id` | `127.0.0.1:8092` (panel presenter, Access) |

Rincian, verifikasi, dan rotate token ada di `docs/0006-akses-publik-tunnel.md`.

## 11. Batas aman

1. Jangan mengubah UFW atau konfigurasi SSH host tanpa perencanaan.
2. Semua uji beban wajib punya timeout dan concurrency terkendali.
3. Hentikan stack setelah uji selesai agar RAM host kembali lega.
4. Jangan menjalankan dua salinan stack bersamaan.

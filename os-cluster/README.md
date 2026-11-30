# Bagirata: Kluster Load Balancing dan Failover Berbasis Linux Cgroups

Implementasi Tema A Tugas Besar Sistem Operasi. Proyek **Bagirata** mendemonstrasikan bagaimana
kontrol sumber daya sistem operasi (cgroups v2, isolasi memory limit, CPU CFS quota) dan
penjadwalan jaringan (HAProxy round-robin) bekerja bersama menciptakan kluster yang adil (*bagirata*)
dan tahan banting terhadap kegagalan node (*failover*).

Dokumen pendukung ada di `../docs/`:

- `0001-arsitektur-mini-kluster.md`
- `0002-runbook-eksekusi-vps.md`
- `0003-rencana-pengujian.md`

## Komponen

| Nama | Image | IP | Port host | Limit |
| :--- | :--- | :--- | :--- | :--- |
| lb | haproxy:2.9-alpine | 10.89.0.10 | 127.0.0.1:8080, 127.0.0.1:8404 (auth), 127.0.0.1:8405 (lokal) | 0,5 CPU, 128 MB |
| worker1 | os-worker:1.0 | 10.89.0.11 | - | 0,5 CPU, 128 MB |
| worker2 | os-worker:1.0 | 10.89.0.12 | - | 0,5 CPU, 128 MB |
| worker3 | os-worker:1.0 | 10.89.0.13 | - | 0,5 CPU, 128 MB |

`os-worker` adalah image Alpine 3.20 dengan busybox httpd dan stress-ng. Isi halaman
adalah nama node (`node-11`, `node-12`, `node-13`) sehingga sebaran beban mudah dihitung.

## Pemakaian

```bash
sudo bash scripts/stack.sh up
sudo bash scripts/stack.sh status
sudo bash scripts/stack.sh down
sudo bash scripts/stack.sh reset   # hapus network dan image juga
```

## Pengujian

```bash
sudo bash scripts/t1-connectivity.sh
sudo bash scripts/t2-loadbalancing.sh
sudo bash scripts/t3-failover.sh
sudo bash scripts/t4-stress.sh
```

Bukti tersimpan di `evidence/TN-nama/`.

## Dashboard visual

`dashboard/server.py` dan `dashboard/index.html` menampilkan alur request, status node,
serta CPU dan RAM aktual dari cgroup. Read-only, bind `127.0.0.1:8090`.

```bash
sudo cp dashboard/os-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now os-dashboard
```

Akses: `ssh -N -L 18090:127.0.0.1:8090 <user>@<vps-host>`, lalu buka `http://127.0.0.1:18090/`.
Penjelasan dan skenario demo ada di `../docs/0005-dashboard-visual.md`.

## Batasan

- Semua node adalah container pada satu host, bukan perangkat fisik terpisah.
- RTT antar node kecil karena berbagi satu kernel.
- Failover disimulasikan dengan `podman pause`.
- Tidak ada port publik. Akses memakai SSH tunnel.

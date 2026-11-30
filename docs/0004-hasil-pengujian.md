# 0004 - Hasil Pengujian

- Tanggal: 30 Nov 2026
- Status: final
- Host: `vps-ai`, Ubuntu 24.04.5, 2 vCPU, 1935 MB RAM
- Stack: rootful podman, network `osnet` 10.89.0.0/24, HAProxy 2.9.15, 3 worker Alpine 3.20
- Bukti mentah: folder `evidence/` di root repo

## 1. Ringkasan

| No | Uji | Hasil | Status |
| :--- | :--- | :--- | :--- |
| 1 | Konektivitas dan topologi | RTT 0,068 sampai 0,071 ms, 0% packet loss, 3 server UP | Lulus |
| 2 | Load balancing | 5000 request, 0 gagal, 3708 req/s, sebaran tepat 100/100/100 | Lulus |
| 3 | Failover | 30000 request, 0 gagal, node DOWN terdeteksi 4,3 detik | Lulus |
| 4 | Resource stress | CPU 46,8% satu core, RAM 77,82 MB, tetap di bawah limit cgroup | Lulus |

## 2. Uji 1 - Konektivitas

Perintah: `podman exec -u 0 lb ping -c 5 10.89.0.1N` untuk N = 1, 2, 3.

| Tujuan | min (ms) | avg (ms) | max (ms) | loss |
| :--- | ---: | ---: | ---: | ---: |
| worker1 10.89.0.11 | 0,046 | 0,069 | 0,104 | 0% |
| worker2 10.89.0.12 | 0,055 | 0,071 | 0,096 | 0% |
| worker3 10.89.0.13 | 0,056 | 0,068 | 0,081 | 0% |

Status di stats HAProxy: `w1 UP`, `w2 UP`, `w3 UP`.

Catatan: RTT kecil karena ketiga node berbagi kernel host yang sama. Angka ini bukan
gambaran LAN fisik dan harus disebut di laporan.

Bukti: `evidence/T1-connectivity/output.txt`.

## 3. Uji 2 - Load balancing

Perintah: `ab -n 5000 -c 20 -k http://127.0.0.1:8080/` dari container `alpine` dengan
`--network host`.

| Metrik | Nilai |
| :--- | :--- |
| Complete requests | 5000 |
| Failed requests | 0 |
| Requests per second | 3708,33 |
| Time per request (mean) | 5,393 ms |
| Transfer rate | 796,71 KB/s |

Sebaran dari 300 request berurutan:

| Node | Jumlah |
| :--- | ---: |
| node-11 | 100 |
| node-12 | 100 |
| node-13 | 100 |

Sebaran dari kolom `stot` HAProxy setelah uji: w1 1768, w2 1767, w3 1767. Selisih 1
karena request pertama sebelum uji.

Bukti: `evidence/T2-loadbalancing/ab.txt`, `distribution.txt`, `stats.csv`.

## 4. Uji 3 - Failover

Perintah: `ab -n 30000 -c 20 -k` berjalan, lalu `podman pause worker2` pada 10:25:54.529
dan `podman unpause worker2` pada 10:26:01.616. Status dipolling tiap 0,5 detik.

| Metrik | Nilai |
| :--- | :--- |
| Complete requests | 30000 |
| Failed requests | 0 |
| Requests per second | 2236,89 |
| Request terlama | 7098 ms (request yang sedang in-flight ke node yang dipause) |
| Deteksi w2 masuk `1/2` (transisi) | 2,3 detik setelah pause |
| Deteksi w2 `DOWN` | 4,3 detik setelah pause |
| w2 kembali `UP` | 3,0 detik setelah unpause |
| Trafik selama w2 mati | dialihkan ke w1 dan w3 |

Tidak ada downtime total. Tidak ada request gagal karena `retries 3` dan
`option redispatch`. Harga yang dibayar adalah satu request in-flight menunggu sampai
batas retry, terlihat dari nilai maksimum 7098 ms.

Bukti: `evidence/T3-failover/output.txt`, `timeline.csv`, `stats-after.csv`.

## 5. Uji 4 - Resource stress

Perintah: `stress-ng --cpu 1 --cpu-load 100 --vm 1 --vm-bytes 64M --vm-keep --timeout 60s`
di dalam `worker2`, dengan limit `--cpus 0.5 --memory 128m`.

| Metrik | Nilai |
| :--- | :--- |
| `cpu.max` | `50000 100000` (0,5 core) |
| `memory.max` | 134217728 byte (128 MiB) |
| CPU aktual worker2 | 46,8% dari satu core, sama dengan 93,5% kuota 0,5 core |
| Periode ter-throttle | 597 periode, 14,2 detik throttled dalam 60 detik |
| RAM worker2 sebelum stress | 36,86 MB |
| RAM worker2 puncak | 77,82 MB (51,72% dari limit) |
| RAM node lain | worker1 40,96 MB, worker3 36,86 MB, lb 7,43 MB |
| Curl selama stress | 30 dari 30 request HTTP 200, terlama 0,047 detik |

Catatan: kolom CPU `podman stats` pada cgroup v2 tidak konsisten antar sampel, sehingga
angka CPU laporan diambil dari delta `usage_usec` di `cpu.stat`, bukan dari `podman stats`.

Bukti: `evidence/T4-stress/stats.csv`, `cpu-stat.csv`, `curl-during-stress.txt`,
`output.txt`.

## 6. Bukti visual

- `evidence/T5-dashboard/haproxy-stats.png`: halaman stats, ketiga server UP dengan
  session count merata.
- `evidence/T5-dashboard/app-response.png`: respons layanan dari load balancer.

## 7. Kesimpulan terhadap rubrik

| Kriteria rubrik | Bukti | Kesimpulan |
| :--- | :--- | :--- |
| Latency tercatat, node Ready | tabel RTT dan status UP | terpenuhi |
| Request terdistribusi merata | 100/100/100 dan `stot` seimbang | terpenuhi |
| Layanan tetap jalan saat satu node mati | 0 gagal dari 30000 request | terpenuhi |
| Kenaikan CPU dan RAM tercatat real-time | CSV 30 sampel dan `cpu.stat` | terpenuhi |

## 8. Batasan yang wajib ditulis di laporan

1. Node adalah container pada satu host, bukan empat perangkat fisik.
2. RTT antar node mencerminkan satu kernel, bukan LAN fisik.
3. Failover memakai `podman pause`, bukan pencabutan daya atau Wi-Fi.
4. Bentuk simulasi perlu persetujuan dosen.
5. Rootful podman dipakai agar bridge network dan limit cgroup berjalan penuh.

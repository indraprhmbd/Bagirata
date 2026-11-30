# 0003 - Rencana Pengujian dan Bukti

- Tanggal: 30 Nov 2026
- Status: active
- Acuan: rubrik Tema A pada `OS-project-context.md` bagian 3

## 1. Prinsip

1. Tiap uji punya skrip sendiri di `os-cluster/scripts/`.
2. Tiap uji menulis bukti ke `evidence/TN-nama/`:
   - `command.txt` perintah yang dijalankan
   - `output.txt` keluaran mentah
   - CSV metrik bila ada
   - `meta.txt` timestamp dan versi image
3. Angka di laporan hanya diambil dari file bukti, bukan perkiraan.
4. Semua uji beban dibatasi: concurrency 20, timeout 60 detik.

## 2. Uji 1 - Konektivitas dan topologi

| Item | Isi |
| :--- | :--- |
| Skenario | ping antar node dan verifikasi heartbeat |
| Perintah | `ping -c 5` dari `lb` ke tiap IP worker |
| Metrik lulus | latency tercatat, semua server status UP di stats |
| Bukti | `T1-connectivity/output.txt`, hasil `;csv` |

Cara baca: kolom status pada CSV HAProxy bernilai `UP` untuk ketiga server. RTT dicatat
dalam ms dan diberi catatan bahwa nilainya kecil karena satu kernel host.

## 3. Uji 2 - Load balancing

| Item | Isi |
| :--- | :--- |
| Skenario | 5000 request, concurrency 20 ke IP load balancer |
| Perintah | `ab -n 5000 -c 20 -k http://127.0.0.1:8080/` |
| Metrik lulus | request sukses tinggi, sebaran merata ke tiga worker |
| Bukti | `T2-loadbalancing/ab.txt`, `distribution.txt`, `stats.csv` |

Sebaran diukur dua cara:
1. Hitung kemunculan `worker-N` pada 300 request berurutan.
2. Kolom `stot` per server pada `;csv` HAProxy.

## 4. Uji 3 - Failover

| Item | Isi |
| :--- | :--- |
| Skenario | pause satu worker saat beban berjalan |
| Perintah | `ab` jalan, `podman pause worker2`, tunggu, `podman unpause worker2` |
| Metrik lulus | layanan tetap jalan, beban dialihkan, downtime total tidak terjadi |
| Bukti | `T3-failover/ab.txt`, `timeline.csv`, `stats-after.csv` |

`timeline.csv` berisi timestamp dan status tiap server yang dipolling 0,5 detik, sehingga
waktu deteksi bisa dihitung.

## 5. Uji 4 - Resource stress

| Item | Isi |
| :--- | :--- |
| Skenario | CPU dan RAM ditekan di dalam satu worker |
| Perintah | `stress-ng --cpu 1 --cpu-load 100 --vm 1 --vm-bytes 64M --timeout 60s` |
| Metrik lulus | kenaikan CPU dan RAM terlihat real-time dan tetap di bawah limit cgroup |
| Bukti | `T4-stress/stats.csv`, `curl-during-stress.txt` |

Tambahan: curl loop ke LB selama stress untuk membuktikan node lain tetap melayani.

## 6. Tabel ringkas untuk laporan

| No | Uji | Metrik utama | Nilai |
| :--- | :--- | :--- | :--- |
| 1 | Konektivitas | RTT antar node, status node | diisi dari T1 |
| 2 | Load balancing | request sukses, sebaran per node | diisi dari T2 |
| 3 | Failover | waktu deteksi, request gagal | diisi dari T3 |
| 4 | Stress | CPU dan RAM per node | diisi dari T4 |

## 7. Batasan yang wajib disebut di laporan

1. Node adalah container pada satu host.
2. RTT bukan angka LAN fisik.
3. Failover memakai pause container.
4. Bentuk simulasi perlu persetujuan dosen.

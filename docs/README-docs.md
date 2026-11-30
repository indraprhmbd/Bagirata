# Dokumentasi - Indeks

| No | File | Status | Ringkasan |
| :--- | :--- | :--- | :--- |
| 0001 | [`0001-arsitektur-mini-kluster.md`](0001-arsitektur-mini-kluster.md) | accepted | Tema A varian ringan: HAProxy + 3 worker container di host Ubuntu, rootful podman, tanpa port publik. |
| 0002 | [`0002-runbook-eksekusi-vps.md`](0002-runbook-eksekusi-vps.md) | active | Langkah deploy, verifikasi, akses tunnel, uji, teardown, troubleshooting. |
| 0003 | [`0003-rencana-pengujian.md`](0003-rencana-pengujian.md) | active | Rencana dan bukti untuk empat uji rubrik Tema A. |
| 0004 | [`0004-hasil-pengujian.md`](0004-hasil-pengujian.md) | final | Hasil terukur empat uji: RTT, sebaran beban, failover tanpa request gagal, stress cgroup. |
| 0005 | [`0005-dashboard-visual.md`](0005-dashboard-visual.md) | active | Dashboard visual read-only untuk audiens awam, sumber data, dan skenario demo. |
| 0006 | [`0006-akses-publik-tunnel.md`](0006-akses-publik-tunnel.md) | active | Akses publik via Cloudflare Tunnel, pemetaan hostname, dan pengamanan berlapis. |
| 0007 | [`0007-demo-interaktif.md`](0007-demo-interaktif.md) | accepted | Demo interaktif: kirim beban, matikan server dengan kode 6 digit, SSE, domain demo dan kendali. |
| 0008 | [`0008-tema-dan-ketahanan-simulasi.md`](0008-tema-dan-ketahanan-simulasi.md) | accepted | Ketahanan beban besar (50.000 req), transparansi penghitungan error, dan Light Mode proyektor. |
| 0009 | [`0009-identitas-dan-branding-bagirata.md`](0009-identitas-dan-branding-bagirata.md) | accepted | Penamaan Bagirata, relevansi teknis konsep keadilan OS (CFS dan cgroup), dan copywriting anti-slop. |
| 0010 | [`0010-client-side-async-engine.md`](0010-client-side-async-engine.md) | accepted | Mesin asinkronus sisi klien: penghapusan kunci global antrean, request fetch multi-soket riil, option pills, dan metrik latensi personal. |
| 0011 | [`0011-evaluasi-haproxy-vs-nginx.md`](0011-evaluasi-haproxy-vs-nginx.md) | accepted | Evaluasi komparatif pemilihan load balancer: keunggulan active probing & redispatch HAProxy dibanding Nginx open source. |
| Slide | [`bagirata-presentation-slide.md`](bagirata-presentation-slide.md) | ready | Panduan komprehensif 10 slide presentasi: materi OS (CFS/cgroups/soket), naskah lisan, dan urutan live demo. |
| Guide | [`PANDUAN-BELAJAR-PRESENTASI.md`](PANDUAN-BELAJAR-PRESENTASI.md) | ready | Panduan belajar, materi konsep OS (kernel/cgroup/CFS), rancangan 8 slide, dan antisipasi Q&A dosen. |

## Konvensi

- Nama file: `00NN-judul-ringkas.md`, Bahasa Indonesia.
- Setiap dokumen baru wajib ditambahkan ke tabel ini dan ke `journal.json`.
- Keputusan arsitektur memakai format ADR (Konteks, Opsi, Keputusan, Konsekuensi).
- Konteks tugas dan rubrik: `OS-project-context.md`.

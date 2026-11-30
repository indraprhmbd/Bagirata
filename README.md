# Bagirata

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![HAProxy](https://img.shields.io/badge/HAProxy-2.9--alpine-yellow.svg)](https://www.haproxy.org/)
[![Podman](https://img.shields.io/badge/Runtime-Podman%204.9-purple.svg)](https://podman.io/)
[![Linux cgroups v2](https://img.shields.io/badge/Kernel-cgroups%20v2-orange.svg)](https://docs.kernel.org/admin-guide/cgroup-v2.html)
[![Ubuntu](https://img.shields.io/badge/Host-Ubuntu%2024.04-E95420.svg)](https://ubuntu.com/)

**Mini cluster for demonstrating load balancing and automatic failover using Linux kernel cgroups v2 and HAProxy.**

Built as a final project for the Operating Systems course (Tema A: Mini Cluster). The name *Bagirata* comes from Javanese, meaning *divided equally*, reflecting the two fairness principles demonstrated:

- Network fairness: HAProxy Round-Robin distributes HTTP requests evenly across three worker nodes.
- Compute fairness: Linux CFS (Completely Fair Scheduler) via cgroup v2 caps each container's CPU and memory, preventing any single process from monopolizing host resources.

## Architecture

```
Browser / Mobile
      |
      | HTTPS (Cloudflare Anycast Tunnel)
      |
  HAProxy 2.9  [lb: 10.89.0.10]
  bridge osnet: 10.89.0.0/24
  round-robin | health-check | redispatch
      |
  ----+----+----
  |        |        |
Worker 1  Worker 2  Worker 3
10.89.0.11 10.89.0.12 10.89.0.13
0.5 CPU    0.5 CPU    0.5 CPU
128 MB     128 MB     128 MB
```

Each resource limit is enforced at the kernel level via `cgroup v2` files (`cpu.max`, `memory.max`) through Podman rootful. No public ports are opened on the host; all external access goes through Cloudflare Tunnel or SSH local port forwarding.

## Benchmark Results

| Test | Scenario | Result |
| :--- | :--- | :--- |
| T1 Connectivity | Ping between containers via virtual bridge | RTT 0.068-0.071 ms, 0% packet loss |
| T2 Load Balancing | 5,000 HTTP requests (concurrency 20) | 0 failed, 3,708 req/s, 33%-33%-34% distribution |
| T3 Failover | 30,000 requests while killing one server | 0 failed, detection in 4.3 seconds |
| T4 Resource Stress | stress-ng inside container | CPU capped at 46.8%, RAM at 77.8 MB (limit: 128 MB) |
| T6 Client Async | 100 requests from browser fetch engine | 0 failed, p50 18 ms, p95 35 ms |

## Repository Structure

```
Bagirata/
├── os-cluster/
│   ├── haproxy/          HAProxy config: round-robin, CORS, active health check
│   ├── web/              Dockerfile and entrypoint for os-worker image
│   ├── dashboard/        Python server + SVG dashboard: cgroup v2 telemetry
│   ├── demo/             Python server + audience UI: async load generator
│   └── scripts/          stack.sh, t1-t4 benchmarks, watchdog.sh
├── docs/                 Architecture decision records (ADR), runbook, results
├── evidence/             Raw benchmark output: CSV files, output logs
├── LICENSE
└── README.md
```

## Prerequisites

| Requirement | Version |
| :--- | :--- |
| Ubuntu | 24.04 LTS |
| Podman | 4.9+ (rootful) |
| cgroups v2 | Enabled (default on Ubuntu 24.04) |
| Python | 3.11+ |

Verify cgroups v2 is active:

```bash
cat /sys/fs/cgroup/cgroup.controllers
# Expected: cpuset cpu io memory hugetlb pids rdma misc
```

## Deployment

**Clone and copy to host:**

```bash
git clone https://github.com/indraprhmbd/Bagirata.git
scp -r Bagirata/os-cluster user@host:/tmp/os-cluster
ssh user@host "sudo install -d /srv/os-cluster \
  && sudo cp -r /tmp/os-cluster/. /srv/os-cluster/ \
  && sudo chmod +x /srv/os-cluster/scripts/*.sh \
  && rm -rf /tmp/os-cluster"
```

**Start the cluster:**

```bash
ssh user@host "sudo bash /srv/os-cluster/scripts/stack.sh up"
ssh user@host "sudo bash /srv/os-cluster/scripts/stack.sh status"
```

**Run benchmarks:**

```bash
ssh user@host "sudo bash /srv/os-cluster/scripts/t1-connectivity.sh"
ssh user@host "sudo bash /srv/os-cluster/scripts/t2-loadbalancing.sh"
ssh user@host "sudo bash /srv/os-cluster/scripts/t3-failover.sh"
ssh user@host "sudo bash /srv/os-cluster/scripts/t4-stress.sh"
```

**Access dashboard locally via SSH tunnel:**

```bash
ssh -N -L 18090:127.0.0.1:8090 user@host
# Open: http://127.0.0.1:18090/
```

**Teardown:**

```bash
ssh user@host "sudo bash /srv/os-cluster/scripts/stack.sh down"
```

## Web Interfaces

Three purpose-built web interfaces are served from the host and exposed publicly via Cloudflare Tunnel:

| Interface | Purpose |
| :--- | :--- |
| `dash.go4.my.id` | Read-only dashboard: SVG request flow animation, live cgroup v2 CPU/RAM metrics |
| `demo.go4.my.id` | Audience page: pure client-side async load generator with per-device server tally |
| `kendali.go4.my.id` | Presenter control panel: burst load, failover toggle, fullscreen QR modal (6-digit PIN) |
| `os.go4.my.id` | HAProxy public endpoint, returns `node-11`, `node-12`, or `node-13` |

## OS Concepts Demonstrated

| Concept | Implementation |
| :--- | :--- |
| CPU scheduling (CFS) | `cpu.max 50000 100000` per container via cgroup v2 |
| Memory isolation | `memory.max 128M` enforced by kernel OOM controller |
| Network namespace isolation | Each container runs in its own network namespace |
| Virtual bridge routing | Linux bridge `osnet` (10.89.0.0/24) with veth pairs |
| I/O multiplexing | HAProxy uses `epoll()` for non-blocking concurrent connections |
| Fault tolerance | Active TCP health probe every 1s (`fall 2 rise 2`) + `option redispatch` |

## Documentation

All architecture decisions, runbooks, and test results are in [`docs/`](docs/):

| File | Description |
| :--- | :--- |
| `0001-arsitektur-mini-kluster.md` | Cluster architecture and host constraints |
| `0002-runbook-eksekusi-vps.md` | Deploy, verify, test, and teardown guide |
| `0003-rencana-pengujian.md` | Test plan for all four rubric items |
| `0004-hasil-pengujian.md` | Empirical benchmark results |
| `0005-dashboard-visual.md` | Dashboard data sources and demo scenarios |
| `0006-akses-publik-tunnel.md` | Cloudflare Tunnel configuration and security |
| `0010-client-side-async-engine.md` | ADR: browser-native async load generator |
| `0011-evaluasi-haproxy-vs-nginx.md` | ADR: HAProxy vs Nginx comparison |
| `bagirata-presentation-slide.md` | 10-slide classroom presentation guide |
| `PANDUAN-BELAJAR-PRESENTASI.md` | Study guide and Q&A preparation |

## Configuration Notes

**HAProxy stats basic auth** (`os-cluster/haproxy/haproxy.cfg`): The default credentials are placeholder values. Change them before exposing the stats endpoint:

```
stats auth admin:<your-password>
```

**Cloudflare Tunnel token**: Stored at `/etc/cloudflared/token` on the host (permission 600, root only). Never commit this file. It is excluded by `.gitignore`.

## License

[MIT](LICENSE) - Indraprhmbd

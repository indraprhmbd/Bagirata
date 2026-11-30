#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EV="$BASE_DIR/evidence/T4-stress"
mkdir -p "$EV"

cat >"$EV/command.txt" <<'EOF'
podman exec worker2 cat /sys/fs/cgroup/cpu.max ; memory.max
podman exec -d worker2 stress-ng --cpu 1 --cpu-load 100 --vm 1 --vm-bytes 64M --vm-keep --timeout 60s
loop 30x: podman stats --no-stream + cgroup cpu.stat + curl http://127.0.0.1:8080/   (interval 2s)
EOF

{
    echo "meta at=$(date -Is)"
    echo "=== limit cgroup worker2 ==="
    podman exec worker2 sh -c 'echo -n "cpu.max="; cat /sys/fs/cgroup/cpu.max; echo -n "memory.max="; cat /sys/fs/cgroup/memory.max'
    echo "=== stats sebelum ==="
    podman stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}' \
        | grep -E '^(lb|worker[0-9])' || true
    echo "=== cpu.stat sebelum ==="
    podman exec worker2 cat /sys/fs/cgroup/cpu.stat
} 2>&1 | tee "$EV/output.txt"

echo "ts,name,cpu,mem_usage,mem_perc" >"$EV/stats.csv"
echo "ts,http_code,time_total" >"$EV/curl-during-stress.txt"
echo "epoch,usage_usec,nr_periods,nr_throttled,throttled_usec" >"$EV/cpu-stat.csv"

podman exec -d worker2 stress-ng --cpu 1 --cpu-load 100 --vm 1 --vm-bytes 64M --vm-keep --timeout 60s

for _ in $(seq 1 30); do
    ts=$(date +%H:%M:%S)
    podman stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}' \
        | grep -E '^(lb|worker[0-9])' \
        | sed "s/^/$ts,/" >>"$EV/stats.csv" || true
    cstat=$(podman exec worker2 cat /sys/fs/cgroup/cpu.stat 2>/dev/null | awk '/^usage_usec/{c=$2} /^nr_periods/{p=$2} /^nr_throttled/{t=$2} /^throttled_usec/{u=$2} END{print c","p","t","u}' || true)
    echo "$(date +%s),$cstat" >>"$EV/cpu-stat.csv"
    curl -s -o /dev/null -w "$ts,%{http_code},%{time_total}\n" --max-time 5 \
        http://127.0.0.1:8080/ >>"$EV/curl-during-stress.txt" || true
    sleep 2
done

{
    echo "=== stats sesudah ==="
    podman stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}' \
        | grep -E '^(lb|worker[0-9])' || true
    echo "=== cpu.stat sesudah ==="
    podman exec worker2 cat /sys/fs/cgroup/cpu.stat
    echo "=== limit dari podman ==="
    podman inspect worker2 -f 'cpus={{.HostConfig.NanoCpus}} mem={{.HostConfig.Memory}}'
    echo "=== ringkasan curl ==="
    awk -F, 'NR>1{c[$2]++} END{for(k in c) print "http="k, c[k]}' "$EV/curl-during-stress.txt"
    echo "=== done at=$(date -Is) ==="
} 2>&1 | tee -a "$EV/output.txt"

head -n 12 "$EV/stats.csv"
tail -n 5 "$EV/cpu-stat.csv"

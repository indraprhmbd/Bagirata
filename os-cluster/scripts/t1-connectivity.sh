#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EV="$BASE_DIR/evidence/T1-connectivity"
mkdir -p "$EV"

CMD="ping -c 5 dari lb ke tiap worker; curl stats CSV"
printf '%s\n' "$CMD" >"$EV/command.txt"
{
    echo "meta at=$(date -Is) host=$(hostname)"
    echo "=== containers ==="
    podman ps --format '{{.Names}}|{{.Status}}'
    echo "=== ping worker1 ==="
    podman exec -u 0 lb ping -c 5 -W 1 10.89.0.11
    echo "=== ping worker2 ==="
    podman exec -u 0 lb ping -c 5 -W 1 10.89.0.12
    echo "=== ping worker3 ==="
    podman exec -u 0 lb ping -c 5 -W 1 10.89.0.13
    echo "=== stats csv ==="
    curl -s 'http://127.0.0.1:8405/;csv' | awk -F, '$1=="be_workers" && $2 ~ /^w[0-9]$/ {print $2","$8","$18}'
    echo "=== done at=$(date -Is) ==="
} 2>&1 | tee "$EV/output.txt"

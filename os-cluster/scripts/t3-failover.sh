#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EV="$BASE_DIR/evidence/T3-failover"
ALPINE_IMAGE="docker.io/library/alpine:3.20"
mkdir -p "$EV"

cat >"$EV/command.txt" <<'EOF'
podman run -d --name loadgen alpine ab -n 30000 -c 20 -k http://127.0.0.1:8080/
poll stats tiap 0.5s
podman pause worker2   (saat beban jalan)
sleep 6
podman unpause worker2
podman logs loadgen
EOF

podman pull -q "$ALPINE_IMAGE" >/dev/null

{
    echo "meta at=$(date -Is)"
    echo "=== stats sebelum ==="
    curl -s 'http://127.0.0.1:8405/;csv' | awk -F, '$1=="be_workers" && $2 ~ /^w[0-9]$/ {print $2","$8","$18}'
} 2>&1 | tee "$EV/output.txt"

podman rm -f loadgen >/dev/null 2>&1 || true
podman run -d --name loadgen --network host "$ALPINE_IMAGE" \
    sh -c 'apk add -q apache2-utils && ab -n 30000 -c 20 -k http://127.0.0.1:8080/' >/dev/null

poll_timeline() {
    local end=$((SECONDS + 22))
    while [ $SECONDS -lt $end ]; do
        local ts
        ts=$(date +%H:%M:%S.%3N)
        local line
        line=$(curl -s 'http://127.0.0.1:8405/;csv' \
            | awk -F, '$1=="be_workers" && $2 ~ /^w[0-9]$/ {printf "%s=%s ", $2, $18}')
        echo "$ts $line"
        sleep 0.5
    done
}

poll_timeline >"$EV/timeline.csv" 2>&1 &
POLL_PID=$!

sleep 4
echo "pause worker2 at $(date +%H:%M:%S.%3N)" | tee -a "$EV/output.txt"
podman pause worker2
sleep 7
echo "unpause worker2 at $(date +%H:%M:%S.%3N)" | tee -a "$EV/output.txt"
podman unpause worker2

wait $POLL_PID || true

for _ in $(seq 1 30); do
    state=$(podman inspect -f '{{.State.Status}}' loadgen 2>/dev/null || echo gone)
    [ "$state" = "running" ] || break
    sleep 1
done

{
    echo "=== stats sesudah ==="
    curl -s 'http://127.0.0.1:8405/;csv' | awk -F, '$1=="be_workers" && $2 ~ /^w[0-9]$/ {print $2","$8","$18}'
    echo "=== ab summary ==="
    podman logs loadgen 2>&1 | tail -n 30
    echo "=== done at=$(date -Is) ==="
} 2>&1 | tee -a "$EV/output.txt"

curl -s 'http://127.0.0.1:8405/;csv' >"$EV/stats-after.csv"
podman rm -f loadgen >/dev/null 2>&1 || true

cat "$EV/output.txt"
echo "=== timeline ==="
cat "$EV/timeline.csv"

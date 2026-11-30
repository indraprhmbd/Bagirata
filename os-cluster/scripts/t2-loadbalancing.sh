#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EV="$BASE_DIR/evidence/T2-loadbalancing"
ALPINE_IMAGE="docker.io/library/alpine:3.20"
mkdir -p "$EV"

cat >"$EV/command.txt" <<'EOF'
podman run --rm --network host alpine ab -n 5000 -c 20 -k http://127.0.0.1:8080/
for i in 1..300: curl -s http://127.0.0.1:8080/
curl -s 'http://127.0.0.1:8405/;csv'
EOF

podman pull -q "$ALPINE_IMAGE" >/dev/null

{
    echo "meta at=$(date -Is)"
    echo "=== stats sebelum ==="
    curl -s 'http://127.0.0.1:8405/;csv' | awk -F, '$1=="be_workers" && $2 ~ /^w[0-9]$/ {print $2","$8","$18}'
} 2>&1 | tee "$EV/output.txt"

{
    echo "=== ab -n 5000 -c 20 ==="
    podman run --rm --network host "$ALPINE_IMAGE" \
        sh -c 'apk add -q apache2-utils && ab -n 5000 -c 20 -k http://127.0.0.1:8080/'
} >"$EV/ab.txt" 2>&1

{
    echo "=== sebaran dari 300 request ==="
    for _ in $(seq 1 300); do curl -s http://127.0.0.1:8080/; done | sort | uniq -c | sort -rn
    echo "=== stats sesudah (stot per server) ==="
    curl -s 'http://127.0.0.1:8405/;csv' | awk -F, '$1=="be_workers" && $2 ~ /^w[0-9]$/ {print $2","$8","$18}'
    echo "=== done at=$(date -Is) ==="
} >"$EV/distribution.txt" 2>&1

curl -s 'http://127.0.0.1:8405/;csv' >"$EV/stats.csv"

tail -n 25 "$EV/ab.txt"
cat "$EV/distribution.txt"

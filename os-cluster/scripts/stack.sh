#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NET="osnet"
SUBNET="10.89.0.0/24"
LB_IP="10.89.0.10"
IMAGE="os-worker:1.0"
HAPROXY_IMAGE="docker.io/library/haproxy:2.9-alpine"
WORKERS="worker1:11 worker2:12 worker3:13"

log() { printf '[stack] %s\n' "$*"; }

ensure_network() {
    if podman network exists "$NET" 2>/dev/null; then
        log "network $NET sudah ada"
    else
        podman network create --subnet "$SUBNET" "$NET" >/dev/null
        log "network $NET dibuat ($SUBNET)"
    fi
}

build_image() {
    if podman image exists "$IMAGE"; then
        log "image $IMAGE sudah ada"
    else
        podman build -t "$IMAGE" "$BASE_DIR/web" >/dev/null
        log "image $IMAGE dibangun"
    fi
}

drop_containers() {
    for c in lb worker1 worker2 worker3; do
        podman rm -f "$c" >/dev/null 2>&1 || true
    done
}

status() {
    echo "--- containers ---"
    podman ps -a --format '{{.Names}}|{{.Status}}|{{.Ports}}' | grep -E '^(lb|worker[0-9])' || true
    echo "--- endpoint ---"
    curl -s -m 3 -o /dev/null -w 'GET http://127.0.0.1:8080/ -> %{http_code}\n' http://127.0.0.1:8080/ || true
    echo "--- stats ---"
    curl -s -m 3 'http://127.0.0.1:8405/;csv' | awk -F, 'NR==1{print "pxname,svname,stot,status"} $1=="be_workers" && $2 ~ /^w[0-9]$/{print $1","$2","$8","$18}' || true
    echo "--- resources ---"
    podman stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}' | grep -E '^(lb|worker[0-9])' || true
}

up() {
    ensure_network
    build_image
    drop_containers
    podman pull -q "$HAPROXY_IMAGE" >/dev/null

    for pair in $WORKERS; do
        name="${pair%%:*}"
        octet="${pair##*:}"
        podman run -d --name "$name" --hostname "$name" \
            --network "$NET" --ip "10.89.0.$octet" \
            -e NODE_NAME="node-$octet" \
            --cpus 0.5 --memory 128m --memory-swap 128m \
            --restart=unless-stopped \
            "$IMAGE" >/dev/null
        log "started $name di 10.89.0.$octet"
    done

    podman run -d --name lb --hostname lb \
        --network "$NET" --ip "$LB_IP" \
        -p 127.0.0.1:8080:8080 -p 127.0.0.1:8404:8404 -p 127.0.0.1:8405:8405 \
        -v "$BASE_DIR/haproxy/haproxy.cfg:/usr/local/etc/haproxy/haproxy.cfg:ro" \
        --cpus 0.5 --memory 128m --memory-swap 128m \
        --restart=unless-stopped \
        "$HAPROXY_IMAGE" >/dev/null
    log "started lb di $LB_IP"

    wait_ready
    status
}

wait_ready() {
    for _ in $(seq 1 20); do
        code=$(curl -s -o /dev/null -m 2 -w '%{http_code}' http://127.0.0.1:8080/ || true)
        if [ "$code" = "200" ]; then
            log "endpoint siap (HTTP 200)"
            return 0
        fi
        sleep 1
    done
    log "endpoint belum 200 setelah 20 detik"
    return 0
}

down() {
    for c in lb worker1 worker2 worker3; do
        if podman container exists "$c" 2>/dev/null; then
            podman rm -f "$c" >/dev/null
            log "removed $c"
        fi
    done
}

reset() {
    down
    if podman network exists "$NET" 2>/dev/null; then
        podman network rm "$NET" >/dev/null
        log "network $NET dihapus"
    fi
    podman rmi -f "$IMAGE" >/dev/null 2>&1 || true
    log "image $IMAGE dihapus"
}

case "${1:-}" in
    up) up ;;
    down) down ;;
    status) status ;;
    reset) reset ;;
    *)
        echo "usage: $0 {up|down|status|reset}"
        exit 1
        ;;
esac

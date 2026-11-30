#!/usr/bin/env bash
# ==============================================================================
# Bagirata - VPS Infrastructure Watchdog & Live Telemetry Inspector
# Mata Kuliah Sistem Operasi - Tema A: Mini Kluster
# ==============================================================================
set -euo pipefail

COLOR_RESET="\033[0m"
COLOR_BOLD="\033[1m"
COLOR_DIM="\033[2m"
COLOR_GREEN="\033[32m"
COLOR_RED="\033[31m"
COLOR_YELLOW="\033[33m"
COLOR_BLUE="\033[34m"
COLOR_CYAN="\033[36m"

function print_header() {
    clear 2>/dev/null || true
    echo -e "${COLOR_BOLD}${COLOR_CYAN}==============================================================================${COLOR_RESET}"
    echo -e "${COLOR_BOLD}${COLOR_CYAN}   BAGIRATA · Live Infrastructure Watchdog & Telemetry Inspector (VPS-AI)    ${COLOR_RESET}"
    echo -e "${COLOR_BOLD}${COLOR_CYAN}==============================================================================${COLOR_RESET}"
    echo -e "${COLOR_DIM}Waktu Host : $(date '+%Y-%m-%d %H:%M:%S %Z') | Kernel: $(uname -r) | Host: $(hostname)${COLOR_RESET}"
    echo -e "${COLOR_DIM}Load Avg   : $(uptime | awk -F'load average:' '{print $2}') | Memori Host: $(free -h | awk '/Mem:/ {print $3 "/" $2}')${COLOR_RESET}"
    echo ""
}

function check_systemd() {
    echo -e "${COLOR_BOLD}[1] Status Layanan Systemd Host${COLOR_RESET}"
    printf "%-26s %-12s %-10s %-12s\n" "Layanan" "Status" "Main PID" "Memory"
    echo -e "${COLOR_DIM}----------------------------------------------------------------------${COLOR_RESET}"
    for svc in os-dashboard os-demo cloudflared-os warp-svc warp-container-bridge; do
        if systemctl is-active --quiet "$svc" 2>/dev/null; then
            status="${COLOR_GREEN}ACTIVE${COLOR_RESET}"
        else
            status="${COLOR_DIM}STOPPED${COLOR_RESET}"
        fi
        pid=$(systemctl show -p MainPID --value "$svc" 2>/dev/null || echo "-")
        mem=$(systemctl show -p MemoryCurrent --value "$svc" 2>/dev/null || echo "0")
        if [[ "$mem" != "[not set]" && "$mem" -gt 0 ]] 2>/dev/null; then
            mem_fmt="$(awk "BEGIN {printf \"%.1f MB\", $mem/1048576}")"
        else
            mem_fmt="-"
        fi
        printf "%-26s %-21b %-10s %-12s\n" "$svc.service" "$status" "$pid" "$mem_fmt"
    done
    echo ""
}

function check_containers_and_cgroups() {
    echo -e "${COLOR_BOLD}[2] Kontainer Podman & Kuota Kernel Cgroups v2${COLOR_RESET}"
    printf "%-10s %-12s %-15s %-14s %-16s %-10s\n" "Node" "Status" "IP Subnet" "RAM (Batas 128M)" "CPU Throttling" "Limits"
    echo -e "${COLOR_DIM}------------------------------------------------------------------------------${COLOR_RESET}"
    
    for c in lb worker1 worker2 worker3; do
        if ! podman container exists "$c" 2>/dev/null; then
            printf "%-10s %-21b %-15s %-14s %-16s %-10s\n" "$c" "${COLOR_RED}MISSING${COLOR_RESET}" "-" "-" "-" "-"
            continue
        fi
        
        raw_status=$(podman inspect "$c" --format '{{.State.Status}}' 2>/dev/null || echo "unknown")
        ip=$(podman inspect "$c" --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' 2>/dev/null || echo "-")
        cid=$(podman inspect "$c" --format '{{.Id}}' 2>/dev/null || echo "")
        
        case "$raw_status" in
            running) status="${COLOR_GREEN}RUNNING${COLOR_RESET}" ;;
            paused)  status="${COLOR_YELLOW}PAUSED${COLOR_RESET}"  ;;
            *)       status="${COLOR_RED}${raw_status^^}${COLOR_RESET}" ;;
        esac
        
        # Cgroup inspection
        cgroup_path="/sys/fs/cgroup/machine.slice/libpod-${cid}.scope"
        ram_fmt="-"
        throttled_fmt="-"
        
        if [[ -d "$cgroup_path" ]]; then
            if [[ -f "$cgroup_path/memory.current" ]]; then
                mem_bytes=$(cat "$cgroup_path/memory.current" 2>/dev/null || echo 0)
                ram_fmt="$(awk "BEGIN {printf \"%.1f MB\", $mem_bytes/1048576}")"
            fi
            if [[ -f "$cgroup_path/cpu.stat" ]]; then
                nr_throttled=$(awk '/nr_throttled/ {print $2}' "$cgroup_path/cpu.stat" 2>/dev/null || echo 0)
                throttled_fmt="${nr_throttled} kali"
            fi
        fi
        
        printf "%-10s %-21b %-15s %-14s %-16s %-10s\n" "$c" "$status" "$ip" "$ram_fmt" "$throttled_fmt" "0.5c / 128M"
    done
    echo ""
}

function check_haproxy_state() {
    echo -e "${COLOR_BOLD}[3] HAProxy Live Routing & Health Probing (127.0.0.1:8405/stats)${COLOR_RESET}"
    printf "%-10s %-10s %-12s %-14s %-12s\n" "Worker" "Status" "Total Req" "Laju/Detik" "Check Status"
    echo -e "${COLOR_DIM}----------------------------------------------------------------------${COLOR_RESET}"
    
    python3 - << 'EOF' 2>/dev/null || echo "Gagal menghubungi metrik HAProxy (port 8405)."
import urllib.request, csv

try:
    with urllib.request.urlopen("http://127.0.0.1:8405/;csv", timeout=2) as resp:
        reader = csv.reader(resp.read().decode().splitlines())
        for row in reader:
            if not row: continue
            pxname, svname = row[0], row[1]
            if pxname == "be_workers" and (svname.startswith("w") or svname.startswith("worker")):
                status = row[17]
                stot = row[4]
                rate = row[46] if len(row) > 46 else "-"
                chk = row[36] if len(row) > 36 else "-"
                color = "\033[32m" if status == "UP" else "\033[31m"
                print(f"{svname:<10} {color}{status:<10}\033[0m {stot:<12} {rate:<14} {chk:<12}")
except Exception as e:
    print(f"Error pembacaan CSV: {e}")
EOF
    echo ""
}

function check_ports() {
    echo -e "${COLOR_BOLD}[4] Pemetaan Port & Soket Lokal (Listening)${COLOR_RESET}"
    printf "%-18s %-16s %-24s\n" "Port Host" "Proses / Daemon" "Tujuan"
    echo -e "${COLOR_DIM}----------------------------------------------------------------------${COLOR_RESET}"
    printf "%-18s %-16s %-24s\n" "127.0.0.1:8080" "HAProxy (lb)" "Pintu Masuk Web Utama (os.go4.my.id)"
    printf "%-18s %-16s %-24s\n" "127.0.0.1:8090" "Python (server.py)" "Dashboard Visual (dash.go4.my.id)"
    printf "%-18s %-16s %-24s\n" "127.0.0.1:8091" "Python (server.py)" "Demo Audiens (demo.go4.my.id)"
    printf "%-18s %-16s %-24s\n" "127.0.0.1:8092" "Python (server.py)" "Kendali Presenter (kendali.go4.my.id)"
    printf "%-18s %-16s %-24s\n" "127.0.0.1:8404" "HAProxy (lb)" "Stats Web Publik (stats.go4.my.id)"
    printf "%-18s %-16s %-24s\n" "127.0.0.1:8405" "HAProxy (lb)" "Stats Internal CSV (tanpa auth)"
    echo ""
}

function check_recent_audit() {
    echo -e "${COLOR_BOLD}[5] Riwayat Kejadian Demo Terbaru (/var/log/os-demo/actions.jsonl)${COLOR_RESET}"
    echo -e "${COLOR_DIM}----------------------------------------------------------------------${COLOR_RESET}"
    log_file="/var/log/os-demo/actions.jsonl"
    if [[ -f "$log_file" ]]; then
        tail -n 5 "$log_file" | python3 - << 'EOF' 2>/dev/null || tail -n 5 "$log_file"
import sys, json

for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
        d = json.loads(line)
        ts = d.get("ts", "")[11:19]
        act = d.get("action", "")
        ip = d.get("ip", "-")
        detail = d.get("detail", {})
        det_str = ", ".join(f"{k}={v}" for k,v in detail.items()) if isinstance(detail, dict) else str(detail)
        print(f"[{ts}] {act.upper():<8} (IP: {ip:<15}) -> {det_str}")
    except Exception:
        print(line)
EOF
    else
        echo -e "${COLOR_DIM}Belum ada catatan aksi tersimpan.${COLOR_RESET}"
    fi
    echo ""
}

function run_once() {
    print_header
    check_systemd
    check_containers_and_cgroups
    check_haproxy_state
    check_ports
    check_recent_audit
}

# Mode seleksi: loop jika argumen -w (watch)
if [[ "${1:-}" == "-w" || "${1:-}" == "--watch" ]]; then
    trap "echo -e '\nKeluar dari watchdog.'; exit 0" SIGINT SIGTERM
    while true; do
        run_once
        echo -e "${COLOR_DIM}Memperbarui setiap 2 detik... Tekan Ctrl+C untuk keluar.${COLOR_RESET}"
        sleep 2
    done
else
    run_once
    echo -e "${COLOR_DIM}Tip: Jalankan '${COLOR_BOLD}$0 -w${COLOR_RESET}${COLOR_DIM}' untuk pemantauan live real-time.${COLOR_RESET}"
fi

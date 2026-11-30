#!/usr/bin/env python3
"""Dashboard read-only untuk os-cluster.

Sumber data:
  - HAProxy stats CSV (http://127.0.0.1:8405/;csv) untuk status dan jumlah request.
  - cgroup v2 setiap container untuk CPU dan RAM aktual.

Tanpa dependensi eksternal. Hanya stdlib Python 3.12.
Bind 127.0.0.1:8090. Tidak ada port publik.
"""

import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

HOST = "127.0.0.1"
PORT = 8090
CSV_URL = "http://127.0.0.1:8405/;csv"
CGROUP_ROOT = "/sys/fs/cgroup"
BASE_DIR = Path(__file__).resolve().parent
INTERVAL = 1.0

NODES = [
    {"id": "worker1", "label": "Server 1", "ip": "10.89.0.11", "server": "w1"},
    {"id": "worker2", "label": "Server 2", "ip": "10.89.0.12", "server": "w2"},
    {"id": "worker3", "label": "Server 3", "ip": "10.89.0.13", "server": "w3"},
]
LB_ID = "lb"

LOCK = threading.Lock()
STATE = {
    "ts": 0,
    "started": time.time(),
    "lb": {"status": "UNKNOWN", "cpu": 0.0, "mem": 0, "memLimit": 0, "cores": 0.0},
    "nodes": [
        {
            "id": n["id"],
            "label": n["label"],
            "ip": n["ip"],
            "status": "UNKNOWN",
            "requests": 0,
            "rps": 0.0,
            "share": 0.0,
            "cpu": 0.0,
            "cores": 0.0,
            "mem": 0,
            "memLimit": 0,
        }
        for n in NODES
    ],
    "totals": {"requests": 0, "rps": 0.0, "errors": 0},
    "events": [],
    "series": [],
}

HANDLES = {}
LAST = {}


def run(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        return out.stdout.strip()
    except Exception:
        return ""


def discover():
    """Ambil cgroup path dan limit tiap container."""
    found = {}
    for cid in [n["id"] for n in NODES] + [LB_ID]:
        raw = run([
            "podman", "inspect", "-f",
            "{{.State.CgroupPath}}|{{.HostConfig.NanoCpus}}|{{.HostConfig.Memory}}",
            cid,
        ])
        if not raw or "|" not in raw:
            continue
        path, ncpu, mem = raw.split("|")[:3]
        try:
            cores = float(ncpu or 0) / 1e9
            mem_bytes = int(mem or 0)
        except ValueError:
            continue
        found[cid] = {
            "dir": CGROUP_ROOT + path,
            "cores": cores,
            "memLimit": mem_bytes,
        }
    return found


def read_cgroup(handle):
    cpu_pct = 0.0
    mem = 0
    try:
        with open(handle["dir"] + "/memory.current") as f:
            mem = int(f.read().strip())
    except OSError:
        mem = 0
    try:
        usage = 0
        with open(handle["dir"] + "/cpu.stat") as f:
            for line in f:
                if line.startswith("usage_usec"):
                    usage = int(line.split()[1])
                    break
        prev = LAST.get(handle["dir"])
        now = time.time()
        if prev and usage >= prev[0]:
            dt = max(now - prev[1], 0.001)
            cpu_pct = (usage - prev[0]) / 1e6 / dt * 100.0
        LAST[handle["dir"]] = (usage, now)
    except OSError:
        cpu_pct = 0.0
    return cpu_pct, mem


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def read_csv():
    """Kembalikan status, stot, error per server, dan total."""
    result = {"servers": {}, "errors": 0}
    try:
        raw = urlopen(CSV_URL, timeout=3).read().decode("utf-8", "replace")
    except Exception:
        return None
    for line in raw.splitlines():
        line = line.lstrip("# ").strip()
        if not line or line.startswith("pxname"):
            continue
        parts = line.split(",")
        if len(parts) < 18:
            continue
        pxname, svname = parts[0], parts[1]
        if pxname != "be_workers" or not svname.startswith("w"):
            continue
        result["servers"][svname] = {
            "status": parts[17],
            "stot": to_int(parts[7]),
            "errors": to_int(parts[12]) + to_int(parts[13]) + to_int(parts[14]),
        }
        result["errors"] += result["servers"][svname]["errors"]
    return result


def add_event(text, level="info"):
    now = time.strftime("%H:%M:%S")
    events = STATE["events"]
    if events and events[0]["text"] == text and events[0]["time"] == now:
        return
    events.insert(0, {"time": now, "text": text, "level": level})
    del events[25:]


def normalize_status(raw):
    if not raw:
        return "UNKNOWN"
    if raw.startswith("UP"):
        return "UP"
    if raw.startswith("DOWN"):
        return "DOWN"
    if raw.startswith("MAINT"):
        return "MAINT"
    return raw


def sample_loop():
    global HANDLES
    last_time = time.time()
    last_stot = {}
    last_errors = 0
    handles_at = 0
    while True:
        try:
            now = time.time()
            if now - handles_at > 20 or not HANDLES:
                HANDLES = discover()
                handles_at = now
                for key in list(LAST):
                    if key not in {h["dir"] for h in HANDLES.values()}:
                        LAST.pop(key, None)

            csv = read_csv()
            dt = max(now - last_time, 0.001)
            total_rps = 0.0
            total_requests = 0
            for node, meta in zip(STATE["nodes"], NODES):
                handle = HANDLES.get(meta["id"])
                if handle:
                    cpu, mem = read_cgroup(handle)
                    node["cpu"] = round(cpu, 1)
                    node["cores"] = handle["cores"]
                    node["mem"] = mem
                    node["memLimit"] = handle["memLimit"]

                if csv is None:
                    node["status"] = "UNKNOWN"
                    continue

                row = csv["servers"].get(meta["server"])
                if not row:
                    node["status"] = "MISSING"
                    continue

                status = normalize_status(row["status"])
                if status != node["status"] and node["status"] != "UNKNOWN":
                    if status == "DOWN":
                        add_event(f"{node['label']} mati, pemeriksaan gagal", "bad")
                    elif status == "UP":
                        add_event(f"{node['label']} hidup kembali", "good")
                node["status"] = status
                node["requests"] = row["stot"]
                total_requests += row["stot"]

                prev = last_stot.get(meta["server"], row["stot"])
                delta = max(row["stot"] - prev, 0)
                rps = delta / dt
                node["rps"] = round(rps, 1)
                total_rps += rps
                last_stot[meta["server"]] = row["stot"]

            if csv is not None:
                errors = csv["errors"]
                if errors > last_errors:
                    add_event(f"{errors - last_errors} request gagal", "bad")
                last_errors = errors
                STATE["totals"]["errors"] = errors

            up_nodes = [n for n in STATE["nodes"] if n["status"] == "UP"]
            num_up = len(up_nodes)
            for node in STATE["nodes"]:
                node["share"] = 0

            if num_up == 1:
                up_nodes[0]["share"] = 100
            elif num_up == 2:
                up_nodes[0]["share"] = 50
                up_nodes[1]["share"] = 50
            elif num_up == 3:
                r = total_requests % 3
                target_idx = 2 if r == 0 else (0 if r == 1 else 1)
                for i, node in enumerate(up_nodes):
                    node["share"] = 34 if i == target_idx else 33
            elif num_up > 3:
                base = 100 // num_up
                rem = 100 % num_up
                for i, node in enumerate(up_nodes):
                    node["share"] = base + (1 if i < rem else 0)

            lb_handle = HANDLES.get(LB_ID)
            if lb_handle:
                cpu, mem = read_cgroup(lb_handle)
                STATE["lb"].update({
                    "cpu": round(cpu, 1),
                    "mem": mem,
                    "memLimit": lb_handle["memLimit"],
                    "cores": lb_handle["cores"],
                    "status": "UP" if csv is not None else "UNKNOWN",
                })
            else:
                STATE["lb"]["status"] = "UP" if csv is not None else "UNKNOWN"

            STATE["ts"] = now
            STATE["totals"]["requests"] = total_requests
            STATE["totals"]["rps"] = round(total_rps, 1)

            series = STATE["series"]
            series.append({"t": int(now), "rps": round(total_rps, 1)})
            del series[:-90]

            last_time = now
            last_stot = last_stot
        except Exception as exc:  # jangan matikan dashboard karena satu error
            add_event(f"sampling error: {type(exc).__name__}", "bad")
        time.sleep(INTERVAL)


class Handler(BaseHTTPRequestHandler):
    server_version = "os-dashboard/1.0"

    def do_GET(self):
        if self.path.startswith("/api/state"):
            with LOCK:
                body = json.dumps(STATE).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in ("/", "/index.html"):
            body = (BASE_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in ("/favicon.svg", "/favicon.ico"):
            fav = BASE_DIR / "favicon.svg"
            if fav.is_file():
                body = fav.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        if self.path.startswith("/fonts/"):
            name = os.path.basename(self.path.split("?")[0])
            path = BASE_DIR / "fonts" / name
            if path.suffix == ".woff2" and path.is_file():
                body = path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "font/woff2")
                self.send_header("Cache-Control", "public, max-age=31536000, immutable")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args):
        pass


def main():
    add_event("Dashboard mulai memantau kluster", "info")
    threading.Thread(target=sample_loop, daemon=True).start()
    time.sleep(1.5)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"dashboard di http://{HOST}:{PORT}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Layanan demo interaktif untuk mini kluster.

Membaca state dari dashboard read-only di 8090, menyajikan halaman audiens
dan panel kendali, menjalankan beban HTTP terbatas, serta mengizinkan
pause/unpause worker hanya dengan kode 6 digit.
"""

import collections
import hashlib
import hmac
import http.cookies
import json
import os
import secrets
import signal
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import actions
import audit
import generator
import limiter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
FONT_DIR = os.path.join(os.path.dirname(BASE_DIR), "dashboard", "fonts")

HOST = "127.0.0.1"
DEMO_PORT = int(os.environ.get("DEMO_PORT", "8091"))
KENDALI_PORT = int(os.environ.get("KENDALI_PORT", "8092"))
DASHBOARD_URL = os.environ.get("DEMO_DASHBOARD", "http://127.0.0.1:8090/api/state")
TARGET_HOST = os.environ.get("DEMO_TARGET_HOST", "127.0.0.1")
TARGET_PORT = int(os.environ.get("DEMO_TARGET_PORT", "8080"))
DEMO_URL = os.environ.get("DEMO_URL", "https://demo.go4.my.id")
CODE_TTL = int(os.environ.get("DEMO_CODE_TTL", "600"))
AUTO_RESUME = int(os.environ.get("DEMO_AUTO_RESUME", "45"))
MAX_DOWN = int(os.environ.get("DEMO_MAX_DOWN", "1"))
MAX_CONCURRENT_JOBS = int(os.environ.get("DEMO_CONCURRENT_JOBS", "10"))
COOKIE_NAME = "os_demo_pass"
COOKIE_TTL = 7200

SECRET = os.urandom(32)

CLUSTER = {"ts": 0, "nodes": [], "totals": {}, "lb": {}, "events": []}
CLUSTER_LOCK = threading.Lock()

ACTIVE_JOBS = {}
ALL_JOBS = collections.OrderedDict()
LAST_JOB = None
JOB_LOCK = threading.Lock()

PAUSED = {}
PAUSED_LOCK = threading.Lock()

CODE = {"value": "", "exp": 0.0, "fails": 0}
CODE_LOCK = threading.Lock()

ACT_WINDOW = limiter.Window(90, 60)
PAUSE_WINDOW = limiter.Window(20, 60)
UNLOCK_WINDOW = limiter.Window(40, 600)
UNLOCK_GLOBAL = limiter.Window(200, 600)
CODE_WINDOW = limiter.Window(10, 60)
OUTBOUND = limiter.Bucket(600, 200)

STARTED = time.time()


def now():
    return time.time()


# ---------------------------------------------------------------- state

def cluster_snapshot():
    with CLUSTER_LOCK:
        data = dict(CLUSTER)
    data["age"] = round(max(0.0, now() - float(data.get("ts") or 0)), 1) if data.get("ts") else 999
    return data


def job_snapshot():
    with JOB_LOCK:
        if ACTIVE_JOBS:
            return next(iter(ACTIVE_JOBS.values())).snapshot()
        return LAST_JOB.snapshot() if LAST_JOB else None


def paused_snapshot():
    with PAUSED_LOCK:
        items = dict(PAUSED)
    return {key: max(0, int(value - now())) for key, value in items.items()}


def payload():
    cluster = cluster_snapshot()
    with JOB_LOCK:
        active_list = [j.snapshot() for j in ACTIVE_JOBS.values()]
        primary_job = active_list[0] if active_list else (LAST_JOB.snapshot() if LAST_JOB else None)
    return {
        "now": round(now(), 3),
        "started": round(STARTED, 3),
        "cluster": cluster,
        "job": primary_job,
        "active_jobs": active_list,
        "active_count": len(active_list),
        "pool": generator.GLOBAL_POOL.snapshot,
        "paused": paused_snapshot(),
        "limits": {"maxDown": MAX_DOWN, "count": 1000, "pace": [50, 400]},
    }


# ---------------------------------------------------------------- auth

def make_cookie(expires):
    raw = str(expires).encode()
    sig = hmac.new(SECRET, raw, hashlib.sha256).hexdigest()[:32]
    return "%d.%s" % (expires, sig)


def check_cookie(value):
    if not value or "." not in value:
        return False
    left, sig = value.rsplit(".", 1)
    try:
        expires = int(left)
    except ValueError:
        return False
    if expires < now():
        return False
    want = hmac.new(SECRET, left.encode(), hashlib.sha256).hexdigest()[:32]
    return hmac.compare_digest(want, sig)


def new_code():
    with CODE_LOCK:
        CODE["value"] = "%06d" % (secrets.randbelow(900000) + 100000)
        CODE["exp"] = now() + CODE_TTL
        CODE["fails"] = 0
        return CODE["value"], CODE["exp"]


def current_code():
    with CODE_LOCK:
        if not CODE["value"] or CODE["exp"] < now():
            return None, 0
        return CODE["value"], max(0, int(CODE["exp"] - now()))


def code_valid(value):
    value = str(value or "").strip()
    with CODE_LOCK:
        if not CODE["value"] or CODE["exp"] < now():
            return False
        if not hmac.compare_digest(CODE["value"], value):
            CODE["fails"] += 1
            if CODE["fails"] >= 20:
                CODE["value"] = ""
                CODE["exp"] = 0.0
                CODE["fails"] = 0
            return False
        return True


# ---------------------------------------------------------------- workers

def poll_dashboard():
    global CLUSTER
    while True:
        try:
            with urllib.request.urlopen(DASHBOARD_URL, timeout=2) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            data.setdefault("ts", now())
            with CLUSTER_LOCK:
                CLUSTER = data
        except (OSError, ValueError, urllib.error.URLError):
            pass
        time.sleep(0.5)


def execute_job(job):
    global LAST_JOB
    try:
        if job.cancel.is_set():
            job.state = "canceled"
            job.reason = "dihentikan sebelum jalan"
        else:
            job.state = "running"
            generator.run(job, TARGET_HOST, TARGET_PORT, on_progress=None)
        audit.log(
            "load",
            ip=job.ip,
            ok=(job.state == "done" and job.fail == 0),
            detail={
                "job": job.id,
                "count": job.count,
                "pace": job.pace,
                "sent": job.sent,
                "fail": job.fail,
                "fail_5xx": getattr(job, "fail_5xx", 0),
                "fail_timeout": getattr(job, "fail_timeout", 0),
                "state": job.state,
                "elapsed": round(job.ended - job.started, 2) if job.started else 0,
            },
        )
    except Exception:
        traceback.print_exc()
        job.state = "failed"
        job.reason = "kesalahan internal"
    finally:
        with JOB_LOCK:
            ACTIVE_JOBS.pop(job.id, None)
            LAST_JOB = job
            ALL_JOBS[job.id] = job
            while len(ALL_JOBS) > 50:
                ALL_JOBS.popitem(last=False)


def watchdog():
    while True:
        expired = []
        with PAUSED_LOCK:
            for key, deadline in list(PAUSED.items()):
                if deadline <= now():
                    expired.append(key)
                    PAUSED.pop(key, None)
        for key in expired:
            ok, message = actions.unpause(key)
            audit.log("auto_resume", detail={"server": key, "ok": ok, "message": message}, ok=ok)
        time.sleep(1.0)


# ---------------------------------------------------------------- handler

class Handler(BaseHTTPRequestHandler):
    server_version = "os-demo/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    # -- util
    def client_ip(self):
        for header in ("CF-Connecting-IP", "X-Real-IP"):
            value = self.headers.get(header)
            if value:
                return value.strip()[:64]
        return self.client_address[0]

    def via_tunnel(self):
        return bool(self.headers.get("CF-Connecting-IP") or self.headers.get("CF-Ray"))

    def host_name(self):
        return (self.headers.get("Host") or "").split(":")[0].strip().lower()

    def is_kendali(self):
        return getattr(self.server, "app_role", "") == "kendali"

    def unlocked(self):
        if self.is_kendali():
            return True
        cookie = http.cookies.SimpleCookie(self.headers.get("Cookie") or "")
        if COOKIE_NAME not in cookie:
            return False
        return check_cookie(cookie[COOKIE_NAME].value)

    def origin_ok(self):
        origin = self.headers.get("Origin")
        if not origin:
            return True
        host = urllib.parse.urlsplit(origin).hostname or ""
        return host.lower() == self.host_name()

    def send_json(self, data, status=200, headers=None):
        body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, content_type, cache="no-store"):
        try:
            with open(path, "rb") as fh:
                body = fh.read()
        except OSError:
            self.send_json({"error": "tidak ditemukan"}, 404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self, limit=4096):
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            raise ValueError("panjang tidak valid")
        if length < 0 or length > limit:
            raise ValueError("body terlalu besar")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ValueError("body bukan JSON")
        if not isinstance(data, dict):
            raise ValueError("body harus objek")
        return data

    @staticmethod
    def clean_server(value):
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        return str(number) if str(number) in actions.WORKERS else None

    @staticmethod
    def clean_int(value, low, high):
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        if number < low or number > high:
            return None
        return number

    # -- GET
    def do_GET(self):
        try:
            path = urllib.parse.urlsplit(self.path).path
            if path == "/healthz":
                self.send_json({"ok": True, "uptime": int(now() - STARTED), "role": self.server.app_role})
                return
            if path == "/api/state":
                self.send_json(payload())
                return
            if path == "/api/session":
                self.send_json({"unlocked": self.unlocked(), "presenter": self.is_kendali()})
                return
            if path == "/api/code":
                if not self.is_kendali():
                    self.send_json({"error": "hanya tersedia di panel kendali"}, 403)
                    return
                allowed, retry = CODE_WINDOW.hit(self.client_ip())
                if not allowed:
                    self.send_json({"error": "terlalu sering"}, 429, {"Retry-After": str(retry)})
                    return
                value, _ = current_code()
                if not value:
                    value, _ = new_code()
                _, ttl = current_code()
                self.send_json({"code": value, "expires_in": ttl, "demo_url": DEMO_URL})
                return
            if path == "/api/stream":
                self.stream()
                return
            if path == "/kendali":
                if not self.is_kendali():
                    self.send_json({"error": "hanya tersedia di panel kendali"}, 404)
                    return
                self.send_file(os.path.join(STATIC_DIR, "presenter.html"), "text/html; charset=utf-8")
                return
            if path in ("/", "/index.html"):
                target = "presenter.html" if self.is_kendali() else "index.html"
                self.send_file(os.path.join(STATIC_DIR, target), "text/html; charset=utf-8")
                return
            if path in ("/favicon.svg", "/favicon.ico"):
                self.send_file(os.path.join(STATIC_DIR, "favicon.svg"), "image/svg+xml", "public, max-age=86400")
                return
            if path.startswith("/static/"):
                self.serve_static(path[len("/static/"):])
                return
            if path.startswith("/fonts/"):
                self.serve_font(path[len("/fonts/"):])
                return
            self.send_json({"error": "tidak ditemukan"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:
            traceback.print_exc()
            self.safe_error()

    def serve_static(self, relative):
        relative = urllib.parse.unquote(relative)
        if not relative or relative.startswith("/") or ".." in relative:
            self.send_json({"error": "tidak ditemukan"}, 404)
            return
        full = os.path.normpath(os.path.join(STATIC_DIR, relative))
        if not full.startswith(STATIC_DIR) or not os.path.isfile(full):
            self.send_json({"error": "tidak ditemukan"}, 404)
            return
        types = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".ico": "image/x-icon",
            ".woff2": "font/woff2",
        }
        ext = os.path.splitext(full)[1].lower()
        cache = "public, max-age=86400" if ext == ".woff2" else "no-store"
        self.send_file(full, types.get(ext, "application/octet-stream"), cache)

    def serve_font(self, relative):
        name = os.path.basename(urllib.parse.unquote(relative))
        if not name.endswith(".woff2"):
            self.send_json({"error": "tidak ditemukan"}, 404)
            return
        full = os.path.join(FONT_DIR, name)
        self.send_file(full, "font/woff2", "public, max-age=31536000, immutable")

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        last_beat = time.monotonic()
        try:
            while True:
                body = json.dumps(payload(), ensure_ascii=False, separators=(",", ":"))
                self.wfile.write(("data: " + body + "\n\n").encode("utf-8"))
                self.wfile.flush()
                if time.monotonic() - last_beat > 15:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    last_beat = time.monotonic()
                time.sleep(0.5)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    # -- POST
    def do_POST(self):
        try:
            path = urllib.parse.urlsplit(self.path).path
            if not self.origin_ok():
                self.send_json({"error": "asal tidak dikenal"}, 403)
                return
            ip = self.client_ip()

            if path == "/api/code":
                if not self.is_kendali():
                    self.send_json({"error": "hanya tersedia di panel kendali"}, 403)
                    return
                allowed, retry = CODE_WINDOW.hit(ip)
                if not allowed:
                    self.send_json({"error": "terlalu sering"}, 429, {"Retry-After": str(retry)})
                    return
                value, expires = new_code()
                audit.log("new_code", ip=ip, detail={"ttl": CODE_TTL})
                self.send_json({"code": value, "expires_in": int(expires - now())})
                return

            if path == "/api/unlock":
                allowed, retry = UNLOCK_WINDOW.hit(ip)
                if not allowed:
                    self.send_json({"error": "terlalu sering, tunggu %d detik" % retry}, 429,
                                   {"Retry-After": str(retry)})
                    return
                allowed, _ = UNLOCK_GLOBAL.hit("all")
                if not allowed:
                    self.send_json({"error": "terlalu banyak percobaan"}, 429)
                    return
                data = self.read_body()
                if not code_valid(data.get("code")):
                    audit.log("unlock", ip=ip, ok=False)
                    self.send_json({"error": "kode salah atau kedaluwarsa"}, 401)
                    return
                expires = int(now()) + COOKIE_TTL
                cookie = "%s=%s; Max-Age=%d; Path=/; HttpOnly; SameSite=Lax" % (
                    COOKIE_NAME, make_cookie(expires), COOKIE_TTL,
                )
                if self.via_tunnel():
                    cookie += "; Secure"
                audit.log("unlock", ip=ip, ok=True)
                self.send_json({"ok": True, "unlocked": True}, headers={"Set-Cookie": cookie})
                return

            if path == "/api/lock":
                cookie = "%s=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax" % COOKIE_NAME
                self.send_json({"ok": True, "unlocked": False}, headers={"Set-Cookie": cookie})
                return

            if path == "/api/act":
                self.act(ip)
                return

            self.send_json({"error": "tidak ditemukan"}, 404)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:
            traceback.print_exc()
            self.safe_error()

    def act(self, ip):
        allowed, retry = ACT_WINDOW.hit(ip)
        if not allowed:
            self.send_json({"error": "terlalu banyak aksi, tunggu %d detik" % retry}, 429,
                           {"Retry-After": str(retry)})
            return
        data = self.read_body()
        action = str(data.get("action") or "")

        if action == "load":
            self.action_load(ip, data)
            return

        if action in ("pause", "resume", "resume_all"):
            if not self.unlocked():
                self.send_json({"error": "butuh kode presenter"}, 403)
                return
            if action == "pause":
                self.action_pause(ip, data)
                return
            if action == "resume":
                self.action_resume(ip, data)
                return
            result = actions.unpause_all()
            with PAUSED_LOCK:
                PAUSED.clear()
            audit.log("resume_all", ip=ip, detail=result)
            self.send_json({"ok": True, "result": result})
            return

        if action == "cancel":
            self.action_cancel(ip, data)
            return

        self.send_json({"error": "aksi tidak dikenal"}, 400)

    def action_load(self, ip, data):
        duration = self.clean_int(data.get("duration"), 1, 300)
        max_c = 50000 if self.is_kendali() else 1000
        max_p = 1000 if self.is_kendali() else 400

        if duration:
            pace = self.clean_int(data.get("pace"), 50, max_p) or 300
            count = pace * duration
        else:
            count = self.clean_int(data.get("count"), 1, max_c)
            pace = self.clean_int(data.get("pace"), 50, max_p)

        if count is None or pace is None:
            self.send_json({"error": "jumlah 1-%d, laju 50-%d" % (max_c, max_p)}, 400)
            return

        with JOB_LOCK:
            if not self.is_kendali():
                if any(j.ip == ip and j.state == "running" for j in ACTIVE_JOBS.values()):
                    self.send_json({"error": "Job Anda sebelumnya masih berjalan di pool bersama"}, 429)
                    return
            if len(ACTIVE_JOBS) >= MAX_CONCURRENT_JOBS:
                self.send_json({"error": "Kapasitas bus penuh (%d job bersamaan). Tunggu salah satu selesai." % MAX_CONCURRENT_JOBS}, 429)
                return

            job = generator.Job(secrets.token_hex(4), count, pace, ip, duration=duration)
            ACTIVE_JOBS[job.id] = job
            ALL_JOBS[job.id] = job

        threading.Thread(target=execute_job, args=(job,), daemon=True).start()
        audit.log("load_request", ip=ip, detail={"job": job.id, "count": count, "pace": pace, "duration": duration})
        self.send_json({
            "ok": True,
            "job": job.id,
            "state": "running",
            "active_jobs": len(ACTIVE_JOBS),
            "pool": generator.GLOBAL_POOL.snapshot,
        }, 202)

    def action_pause(self, ip, data):
        number = self.clean_server(data.get("server"))
        if number is None:
            self.send_json({"error": "server harus 1, 2, atau 3"}, 400)
            return
        allowed, retry = PAUSE_WINDOW.hit(ip)
        if not allowed:
            self.send_json({"error": "tunggu %d detik sebelum mematikan lagi" % retry}, 429,
                           {"Retry-After": str(retry)})
            return
        with PAUSED_LOCK:
            if number in PAUSED:
                self.send_json({"error": "server %s sudah mati" % number}, 409)
                return
            if len(PAUSED) >= MAX_DOWN:
                self.send_json({"error": "maksimal %d server mati" % MAX_DOWN}, 409)
                return
        if actions.running_count() <= 1:
            self.send_json({"error": "tidak boleh semua server mati"}, 409)
            return
        ok, message = actions.pause(number)
        if not ok:
            audit.log("pause", ip=ip, ok=False, detail={"server": number, "message": message})
            self.send_json({"error": "gagal mematikan server: " + message}, 503)
            return
        with PAUSED_LOCK:
            PAUSED[number] = now() + AUTO_RESUME
        audit.log("pause", ip=ip, detail={"server": number})
        self.send_json({"ok": True, "server": number, "auto_resume": AUTO_RESUME})

    def action_resume(self, ip, data):
        number = self.clean_server(data.get("server"))
        if number is None:
            self.send_json({"error": "server harus 1, 2, atau 3"}, 400)
            return
        with PAUSED_LOCK:
            PAUSED.pop(number, None)
        ok, message = actions.unpause(number)
        audit.log("resume", ip=ip, ok=ok, detail={"server": number, "message": message})
        if not ok:
            self.send_json({"error": "gagal menghidupkan server: " + message}, 503)
            return
        self.send_json({"ok": True, "server": number})

    def action_cancel(self, ip, data):
        job_id = str(data.get("job") or "")
        with JOB_LOCK:
            if not job_id and self.unlocked():
                count = 0
                for j in list(ACTIVE_JOBS.values()):
                    j.cancel.set()
                    count += 1
                audit.log("cancel_all", ip=ip, detail={"canceled": count})
                self.send_json({"ok": True, "canceled": count})
                return

            target = ACTIVE_JOBS.get(job_id) or ALL_JOBS.get(job_id) or LAST_JOB
        if not target or (job_id and target.id != job_id):
            self.send_json({"error": "job tidak ditemukan"}, 404)
            return
        if target.ip != ip and not self.unlocked():
            self.send_json({"error": "bukan job kamu"}, 403)
            return
        if target.state != "running":
            self.send_json({"error": "job sudah selesai"}, 409)
            return
        target.cancel.set()
        audit.log("cancel", ip=ip, detail={"job": target.id})
        self.send_json({"ok": True})

    def safe_error(self):
        try:
            self.send_json({"error": "kesalahan internal"}, 500)
        except OSError:
            pass


def main():
    print("os-demo mulai: demo di http://%s:%d, kendali di http://%s:%d" % (HOST, DEMO_PORT, HOST, KENDALI_PORT))
    threading.Thread(target=poll_dashboard, daemon=True).start()
    threading.Thread(target=watchdog, daemon=True).start()

    healed = actions.unpause_all()
    audit.log("service_start", detail=healed)

    demo_server = ThreadingHTTPServer((HOST, DEMO_PORT), Handler)
    demo_server.daemon_threads = True
    demo_server.allow_reuse_address = True
    demo_server.app_role = "demo"

    kendali_server = ThreadingHTTPServer((HOST, KENDALI_PORT), Handler)
    kendali_server.daemon_threads = True
    kendali_server.allow_reuse_address = True
    kendali_server.app_role = "kendali"

    def stop(_signum, _frame):
        threading.Thread(target=demo_server.shutdown, daemon=True).start()
        threading.Thread(target=kendali_server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    threading.Thread(target=kendali_server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
    try:
        demo_server.serve_forever(poll_interval=0.5)
    finally:
        demo_server.server_close()
        kendali_server.server_close()


if __name__ == "__main__":
    main()

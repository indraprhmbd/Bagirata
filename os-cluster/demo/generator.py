"""Generator beban HTTP terkendali, maksimal 20 koneksi bersamaan."""

import http.client
import socket
import threading
import time

MAX_WORKERS = 30


class ConcurrencyPool:
    """Pool agregator koneksi global untuk membatasi bus concurrency kluster secara transparan."""

    def __init__(self, size=MAX_WORKERS):
        self.size = size
        self.sem = threading.BoundedSemaphore(size)
        self.lock = threading.Lock()
        self.active = 0
        self.peak = 0

    def acquire(self, timeout=None):
        acquired = self.sem.acquire(timeout=timeout) if timeout is not None else self.sem.acquire()
        if acquired:
            with self.lock:
                self.active += 1
                if self.active > self.peak:
                    self.peak = self.active
        return acquired

    def release(self):
        with self.lock:
            self.active = max(0, self.active - 1)
        self.sem.release()

    @property
    def snapshot(self):
        with self.lock:
            act = self.active
            tot = self.size
            return {
                "active": act,
                "total": tot,
                "pct": round((act / tot) * 100, 1) if tot else 0.0,
                "peak": self.peak,
            }


GLOBAL_POOL = ConcurrencyPool(size=MAX_WORKERS)


def percentile(values, ratio):
    if not values:
        return 0.0
    index = int(round((len(values) - 1) * ratio))
    return round(values[index], 1)


class Job:
    def __init__(self, jid, count, pace, ip, duration=None):
        self.id = jid
        self.count = count
        self.pace = pace
        self.ip = ip
        self.duration = duration
        self.state = "queued"
        self.cancel = threading.Event()
        self.lock = threading.Lock()
        self.sent = 0
        self.ok = 0
        self.fail = 0
        self.fail_5xx = 0
        self.fail_timeout = 0
        self.inflight = 0
        self.lat = []
        self.created = time.time()
        self.started = 0.0
        self.ended = 0.0
        self.reason = ""

    def note(self, ok, ms, err_type=None):
        with self.lock:
            self.sent += 1
            if ok:
                self.ok += 1
            else:
                self.fail += 1
                if err_type == "5xx":
                    self.fail_5xx += 1
                elif err_type == "timeout":
                    self.fail_timeout += 1
            self.lat.append(ms)

    def snapshot(self):
        with self.lock:
            lat = sorted(self.lat)
            sent = self.sent
            started = self.started
            ended = self.ended
            elapsed = (ended or time.time()) - started if started else 0.0
            return {
                "id": self.id,
                "count": self.count,
                "pace": self.pace,
                "state": self.state,
                "sent": sent,
                "ok": self.ok,
                "fail": self.fail,
                "fail_5xx": self.fail_5xx,
                "fail_timeout": self.fail_timeout,
                "inflight": self.inflight,
                "p50": percentile(lat, 0.50),
                "p95": percentile(lat, 0.95),
                "elapsed": round(max(0.0, elapsed), 2),
                "rate": round(sent / elapsed, 0) if elapsed > 0.05 else 0,
                "reason": self.reason,
            }


def _one(job, pool, host, port, timeout):
    started = time.perf_counter()
    ok = False
    err_type = None
    conn = None
    try:
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        conn.request("GET", "/", headers={"Connection": "close", "Accept": "*/*"})
        resp = conn.getresponse()
        resp.read()
        ok = 200 <= resp.status < 400
        if not ok:
            err_type = "5xx" if resp.status >= 500 else "4xx"
    except (TimeoutError, socket.timeout):
        err_type = "timeout"
        ok = False
    except (OSError, http.client.HTTPException):
        err_type = "net_err"
        ok = False
    finally:
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass
        ms = (time.perf_counter() - started) * 1000.0
        job.note(ok, ms, err_type)
        with job.lock:
            job.inflight -= 1
        pool.release()


def run(job, host, port, on_progress=None, worker_timeout=8.0, pool=None):
    if pool is None:
        pool = GLOBAL_POOL

    job.state = "running"
    job.started = time.time()
    if job.duration:
        effective_deadline = job.started + float(job.duration)
    else:
        expected_sec = float(job.count) / max(float(job.pace), 1.0)
        dynamic_limit = max(expected_sec * 1.5 + 15.0, 30.0)
        effective_deadline = job.started + dynamic_limit

    interval = 1.0 / float(job.pace)
    next_at = time.monotonic()
    last_report = 0.0

    target_count = job.count if not job.duration else 1000000000

    for _ in range(target_count):
        if job.cancel.is_set():
            job.state = "canceled"
            job.reason = "dihentikan"
            break
        if time.time() > effective_deadline:
            if job.duration:
                job.state = "done"
                job.reason = "durasi %d detik selesai" % int(job.duration)
            else:
                job.state = "timeout"
                job.reason = "melewati batas waktu"
            break

        next_at += interval
        delay = next_at - time.monotonic()
        while delay > 0:
            if job.cancel.is_set():
                break
            time.sleep(min(delay, 0.05))
            delay = next_at - time.monotonic()
        if job.cancel.is_set():
            job.state = "canceled"
            job.reason = "dihentikan"
            break

        pool.acquire()
        with job.lock:
            job.inflight += 1
        threading.Thread(
            target=_one,
            args=(job, pool, host, port, worker_timeout),
            daemon=True,
        ).start()

        now = time.monotonic()
        if on_progress and now - last_report > 0.12:
            last_report = now
            on_progress(job)

    # Menunggu request in-flight yang tersisa selesai diproses
    drain_deadline = time.monotonic() + worker_timeout + 1.0
    while time.monotonic() < drain_deadline:
        with job.lock:
            if job.inflight <= 0:
                break
        time.sleep(0.02)

    if job.state == "running":
        job.state = "done"
    job.ended = time.time()
    if on_progress:
        on_progress(job)
    return job

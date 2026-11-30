"""Aksi terkontrol terhadap container. Argumen tetap, tanpa shell."""

import shutil
import subprocess
import threading

PODMAN = shutil.which("podman") or "/usr/bin/podman"
WORKERS = {"1": "worker1", "2": "worker2", "3": "worker3"}
LOCK = threading.Lock()


def _run(args):
    try:
        proc = subprocess.run(
            [PODMAN] + args,
            capture_output=True,
            text=True,
            timeout=15,
        )
        message = (proc.stderr or proc.stdout or "").strip()
        return proc.returncode == 0, message
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def pause(number):
    name = WORKERS.get(str(number))
    if not name:
        return False, "server tidak dikenal"
    return _run(["pause", name])


def unpause(number):
    name = WORKERS.get(str(number))
    if not name:
        return False, "server tidak dikenal"
    return _run(["unpause", name])


def unpause_all():
    result = {}
    for key in WORKERS:
        ok, msg = unpause(key)
        result[key] = {"ok": ok, "message": msg}
    return result


def status():
    """Kembalikan dict nama container -> status singkat."""
    ok, out = _run(["ps", "--format", "{{.Names}}|{{.Status}}"])
    if not ok:
        return {}
    data = {}
    for line in out.splitlines():
        if "|" not in line:
            continue
        name, state = line.split("|", 1)
        data[name.strip()] = state.strip()
    return data


def running_count():
    data = status()
    count = 0
    for name in WORKERS.values():
        state = data.get(name, "").lower()
        if state.startswith("up"):
            count += 1
    return count

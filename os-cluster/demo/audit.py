"""Catatan aksi demo. Satu baris JSON per kejadian."""

import datetime
import json
import os
import threading

LOG_DIR = os.environ.get("DEMO_LOG_DIR", "/var/log/os-demo")
LOG_FILE = os.path.join(LOG_DIR, "actions.jsonl")
LOCK = threading.Lock()
ENABLED = {"ok": False}


def _prepare():
    try:
        os.makedirs(LOG_DIR, mode=0o750, exist_ok=True)
        ENABLED["ok"] = True
    except OSError:
        ENABLED["ok"] = False


def log(action, ip="", detail=None, ok=True):
    if not ENABLED["ok"]:
        return
    row = {
        "ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "action": action,
        "ip": ip,
        "ok": bool(ok),
    }
    if detail:
        row["detail"] = detail
    line = json.dumps(row, ensure_ascii=False)
    with LOCK:
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass


def tail(limit=15):
    if not ENABLED["ok"]:
        return []
    out = []
    with LOCK:
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as fh:
                for line in fh.readlines()[-limit:]:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        continue
        except OSError:
            return []
    out.reverse()
    return out


_prepare()

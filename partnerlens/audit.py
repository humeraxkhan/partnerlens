"""Append-only log with one line of JSON for every answer."""

import json
from datetime import datetime, timezone

from . import config


def record(entry, path=None):
    path = path or config.AUDIT_LOG
    path.parent.mkdir(exist_ok=True)
    line = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, default=str) + "\n")


def read(limit=50, path=None):
    path = path or config.AUDIT_LOG
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
    return [json.loads(line) for line in reversed(lines)]

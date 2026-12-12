"""Self-guards for unattended jobs: free disk space and log size.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import glob
import os
import shutil


def disk_ok(min_gb: float = 10, path: str = "/", usage=shutil.disk_usage) -> bool:
    return usage(path).free >= min_gb * 1024 ** 3


def prune_logs(log_dir: str, keep: int = 14, max_bytes: int = 1_000_000) -> None:
    if not os.path.isdir(log_dir):
        return
    logs = sorted(glob.glob(os.path.join(log_dir, "*.log")), key=os.path.getmtime)
    for old in logs[:-keep] if len(logs) > keep else []:
        os.remove(old)
    for p in glob.glob(os.path.join(log_dir, "*.log")):
        if os.path.getsize(p) > max_bytes:
            with open(p, "rb") as f:
                f.seek(-max_bytes, os.SEEK_END)
                tail = f.read()
            with open(p, "wb") as f:
                f.write(tail)

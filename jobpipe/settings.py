"""Settings, stored in profile/config.json (never committed).

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json
from pathlib import Path

DEFAULTS = {
    "port": 8765,
    "max_leads": 8,
    "expected_email": None,   # set by ./jobs auto on from `claude auth status`
    "config_dir": None,       # CLAUDE_CONFIG_DIR in use at setup (None means ~/.claude)
    "claude_path": None,      # absolute path, because launchd has a short PATH
    "interest": "",           # extra interest that earns the interest_fit point
}


def _path(root):
    return Path(root) / "profile" / "config.json"


def load(root):
    s = dict(DEFAULTS)
    p = _path(root)
    if p.exists():
        s.update(json.loads(p.read_text()))
    s["db_path"] = str(Path(root) / "data" / "board.sqlite")
    return s


def save(root, changes):
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(p.read_text()) if p.exists() else {}
    cur.update(changes)
    p.write_text(json.dumps(cur, indent=2) + "\n")

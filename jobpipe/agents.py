"""macOS background jobs (launchd): the board, the 7am sweep and the reminder check.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import os
import plistlib
import subprocess
from pathlib import Path

PREFIX = "io.github.job-search-pipeline"
NAMES = ("server", "sweep", "notifier")
PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"


def _path(claude_path):
    """Put Claude's own folder first, so an npm or nvm install finds its node."""
    dirs = []
    if claude_path:
        for d in (os.path.dirname(claude_path), os.path.dirname(os.path.realpath(claude_path))):
            if d and d not in dirs:
                dirs.append(d)
    return ":".join(dirs + [PATH])


def label(name):
    return f"{PREFIX}.{name}"


def plist(name, root, python, claude_path=None):
    root = Path(root)
    args = {"server": ["serve"], "sweep": ["sweep", "--scheduled"], "notifier": ["notify"]}[name]
    d = {
        "Label": label(name),
        "ProgramArguments": [python, "-m", "jobpipe.cli", *args],
        "WorkingDirectory": str(root),
        "EnvironmentVariables": {"PATH": _path(claude_path)},
        "StandardOutPath": str(root / "logs" / f"{name}.log"),
        "StandardErrorPath": str(root / "logs" / f"{name}.log"),
    }
    if name == "server":
        d.update(RunAtLoad=True, KeepAlive=True)
    elif name == "sweep":
        d["StartCalendarInterval"] = {"Hour": 7, "Minute": 0}
    else:
        d.update(StartInterval=900, RunAtLoad=True)
    return plistlib.dumps(d).decode()


def _dir(home):
    return Path(home) / "Library" / "LaunchAgents"


def install(root, python, run=subprocess.run, home=None, uid=None, claude_path=None):
    home, uid = home or Path.home(), uid if uid is not None else os.getuid()
    (Path(root) / "logs").mkdir(parents=True, exist_ok=True)
    _dir(home).mkdir(parents=True, exist_ok=True)
    for n in NAMES:
        p = _dir(home) / f"{label(n)}.plist"
        p.write_text(plist(n, root, python, claude_path))
        run(["launchctl", "enable", f"gui/{uid}/{label(n)}"], capture_output=True)
        run(["launchctl", "bootout", f"gui/{uid}/{label(n)}"], capture_output=True)
        run(["launchctl", "bootstrap", f"gui/{uid}", str(p)], capture_output=True)


def uninstall(run=subprocess.run, home=None, uid=None):
    """Stop all three for good. `disable` keeps them off after a restart."""
    home, uid = home or Path.home(), uid if uid is not None else os.getuid()
    for n in NAMES:
        run(["launchctl", "bootout", f"gui/{uid}/{label(n)}"], capture_output=True)
        run(["launchctl", "disable", f"gui/{uid}/{label(n)}"], capture_output=True)
        p = _dir(home) / f"{label(n)}.plist"
        if p.exists():
            p.unlink()


def states(run=subprocess.run, uid=None):
    uid = uid if uid is not None else os.getuid()
    out = {}
    for n in NAMES:
        r = run(["launchctl", "print", f"gui/{uid}/{label(n)}"], capture_output=True, text=True)
        if r.returncode != 0:
            out[n] = "off"
        else:
            line = next((l for l in r.stdout.splitlines() if l.strip().startswith("state =")), "state = on")
            out[n] = line.split("=", 1)[1].strip()
    return out

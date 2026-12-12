"""Checks that everything the pipeline needs is installed.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json, shutil, subprocess, sys
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Check = namedtuple("Check", "name ok fix")
MIN_FREE_GB = 10


def _disk_free_gb():
    return shutil.disk_usage(str(ROOT)).free / 1e9


def _claude_logged_in():
    try:
        out = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, timeout=30).stdout
        return bool(json.loads(out).get("loggedIn"))
    except Exception:
        return False


def _docx_installed():
    return (ROOT / "node_modules" / "docx").is_dir()


def run(which=shutil.which, disk_free_gb=_disk_free_gb, claude_logged_in=_claude_logged_in,
        docx_installed=_docx_installed, python=tuple(sys.version_info[:2]), app_exists=lambda p: Path(p).exists()):
    out = [Check("Python 3.11+", python >= (3, 11), "brew install python")]
    out.append(Check("Node", bool(which("node")), "brew install node"))
    out.append(Check("docx package", bool(which("node")) and docx_installed(), "npm install  (run inside this folder)"))
    soffice = which("soffice") or app_exists("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    out.append(Check("LibreOffice", bool(soffice), "brew install --cask libreoffice"))
    out.append(Check("pdfinfo and pdftotext", bool(which("pdfinfo") and which("pdftotext")), "brew install poppler"))
    has_claude = bool(which("claude"))
    out.append(Check("Claude Code", has_claude, "Install Claude Code: https://claude.com/claude-code"))
    out.append(Check("Claude sign-in", has_claude and claude_logged_in(), "Run: claude   then type /login and follow the steps"))
    free = disk_free_gb()
    out.append(Check("Disk space", free >= MIN_FREE_GB, f"Only {free:.0f} GB free; free up at least {MIN_FREE_GB} GB"))
    return out


def report(results):
    for c in results:
        print(("  ok    " if c.ok else "  MISSING ") + c.name + ("" if c.ok else "\n          fix: " + c.fix))
    return all(c.ok for c in results)

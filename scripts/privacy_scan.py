#!/usr/bin/env python3
"""Block pushes that contain personal details.

Reads terms (one per line) from ~/.config/job-pipeline/denylist.txt, which
lives outside the repo, and scans the files given (default: git ls-files).
Exit 1 when any term is found.
"""
import os, subprocess, sys

import re

DENYLIST = os.path.expanduser("~/.config/job-pipeline/denylist.txt")
EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
SAFE_DOMAINS = ("example.com", "example.org", "example.net", "users.noreply.github.com", "noreply.github.com", "anthropic.com")
PHONE = re.compile(r"(?:\+\d{1,3}[\s.-]?)?\(?(\d{3})\)?[\s.-](\d{3})[\s.-]\d{4}\b")


def pii(text):
    """Real-looking emails and phone numbers. Fictional ones (example.com, 555) and lines marked pii-ok pass."""
    found = []
    for line in text.splitlines():
        if "pii-ok" in line:
            continue
        for m in EMAIL.finditer(line):
            if not m.group(1).lower().endswith(SAFE_DOMAINS):
                found.append(m.group(0))
        for m in PHONE.finditer(line):
            if "555" not in (m.group(1), m.group(2)):
                found.append(m.group(0))
    return found


def scan(paths, terms):
    terms = [t for t in (x.strip() for x in terms) if t and not t.startswith("#")]
    hits = []
    if not terms:
        return hits
    for p in paths:
        try:
            with open(p, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if b"\x00" in data:
            continue
        text = data.decode("utf-8", "replace")
        for n, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            for t in terms:
                if t.lower() in low:
                    hits.append((p, n, t))
    return hits


def scan_commits(log, terms):
    """log: records split by \x1e, fields by \x1f, first field the commit id."""
    terms = [t.lower() for t in (x.strip() for x in terms) if t and not t.startswith("#")]
    bad = []
    for rec in log.split("\x1e"):
        rec = rec.strip()
        if rec and any(t in rec.lower() for t in terms):
            bad.append(rec.split("\x1f")[0])
    return bad


def scan_push(stdin_text, terms, cwd=None):
    """Check every commit a push would send (from the pre-push hook's stdin): metadata and full diff."""
    pats = [t.lower() for t in (x.strip() for x in terms) if t and not t.startswith("#")]
    bad = []
    for line in stdin_text.splitlines():
        parts = line.split()
        if len(parts) != 4 or set(parts[1]) == {"0"}:
            continue
        local, remote = parts[1], parts[3]
        rng = [local, "--not", "--remotes"] if set(remote) == {"0"} else [f"{remote}..{local}"]
        shas = subprocess.run(["git", "rev-list", *rng], capture_output=True, text=True, cwd=cwd).stdout.split()
        for sha in shas:
            body = subprocess.run(["git", "show", "--format=fuller", sha], capture_output=True, text=True, cwd=cwd).stdout.lower()
            if any(t in body for t in pats):
                bad.append(sha)
    return bad


GIT_LOG = ["git", "log", "--all", "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"]


def main(argv):
    terms = []
    if os.path.exists(DENYLIST):
        with open(DENYLIST) as f:
            terms = f.read().splitlines()
    else:
        print("no personal deny list at " + DENYLIST + "; checking for emails and phone numbers only")
    pre_push = argv[:1] == ["--pre-push"]
    if pre_push:
        argv = []
    paths = argv or subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
    hits = scan(paths, terms)
    for p in paths:
        try:
            data = open(p, "rb").read()
        except OSError:
            continue
        if b"\x00" not in data:
            for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
                if pii(line):
                    hits.append((p, n, "email or phone"))
    bad_commits = 0
    if not argv:
        log = subprocess.run(GIT_LOG, capture_output=True, text=True).stdout
        for sha in scan_commits(log, terms):
            print(f"PRIVATE DETAIL in commit {sha[:7]} (author, committer or message)")
            bad_commits += 1
    for p, n, _ in hits:
        print(f"PRIVATE DETAIL in {p}:{n}")  # never print the term itself
    if pre_push:
        for sha in scan_push(sys.stdin.read(), terms):
            print(f"PRIVATE DETAIL in commit {sha[:7]} being pushed")
            bad_commits += 1
    if hits or bad_commits:
        print(f"{len(hits) + bad_commits} match(es). Push blocked.")
        return 1
    print(f"privacy scan: {len(paths)} files clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

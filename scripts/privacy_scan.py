#!/usr/bin/env python3
"""Block pushes that contain personal details.

Reads terms (one per line) from ~/.config/job-pipeline/denylist.txt, which
lives outside the repo, and scans the files given (default: git ls-files).
Exit 1 when any term is found.
"""
import os, subprocess, sys

DENYLIST = os.path.expanduser("~/.config/job-pipeline/denylist.txt")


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


GIT_LOG = ["git", "log", "--all", "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"]


def main(argv):
    if not os.path.exists(DENYLIST):
        print("privacy scan skipped: no deny list at " + DENYLIST)
        return 0
    with open(DENYLIST) as f:
        terms = f.read().splitlines()
    paths = argv or subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
    hits = scan(paths, terms)
    bad_commits = 0
    if not argv:
        log = subprocess.run(GIT_LOG, capture_output=True, text=True).stdout
        for sha in scan_commits(log, terms):
            print(f"PRIVATE DETAIL in commit {sha[:7]} (author, committer or message)")
            bad_commits += 1
    for p, n, _ in hits:
        print(f"PRIVATE DETAIL in {p}:{n}")  # never print the term itself
    if hits or bad_commits:
        print(f"{len(hits) + bad_commits} match(es). Push blocked.")
        return 1
    print(f"privacy scan: {len(paths)} files clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

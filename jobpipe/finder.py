"""Job finder: guard checks, one headless Claude search, then validated import.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .guards import disk_ok
from .importer import import_leads, norm_link
from .notify import send
from .store import connect, list_apps

CLAUDE_TIMEOUT = 1440  # seconds; a whole run is capped at 25 minutes


def _dir(p):
    return os.path.normpath(os.path.expanduser(str(p))).rstrip("/")


def account_ok(status: dict, expected_email, config_dir) -> bool:
    """Run only on the account recorded at setup. Fails closed."""
    if not expected_email or not config_dir or not status.get("loggedIn"):
        return False
    if not status.get("configDirectory") or _dir(status["configDirectory"]) != _dir(config_dir):
        return False
    email = status.get("email")
    if email:
        return email.lower() == expected_email.lower()
    # Token mode (claude setup-token) reports no email: accept it only on the recorded config folder.
    return status.get("authMethod") == "oauth_token"


def _years(facts):
    starts = [r.get("start", "") for r in facts.get("roles") or [] if r.get("start")]
    return min(starts)[:4] if starts else "unknown"


def facts_block(facts: dict) -> str:
    lines = [f"- Working since {_years(facts)}. Target titles: {', '.join(facts.get('target_titles') or []) or 'not set'}."]
    for r in facts.get("roles") or []:
        did = "; ".join(r.get("did") or [])
        tools = ", ".join(r.get("tools") or [])
        team = f" Team: {r['team_size']}." if r.get("team_size") else ""
        lines.append(f"- {r.get('title', '')}, {r.get('start', '')} to {r.get('end') or 'present'}: {did}."
                     f"{' Tools: ' + tools + '.' if tools else ''}{team}")
    for p in facts.get("projects") or []:
        lines.append(f"- Project {p.get('name', '')}: {'; '.join(p.get('did') or [])}.")
    for k, label in (("skills", "Skills"), ("certifications", "Certifications"), ("education", "Education")):
        if facts.get(k):
            lines.append(f"- {label}: {', '.join(facts[k])}.")
    return "\n".join(lines)


def build_prompt(template: str, facts: dict, resume: dict, settings: dict, apps: list, today: str) -> str:
    floor = facts.get("salary_floor") or {}
    floor_txt = f"{floor.get('amount')} {floor.get('currency', '')} per {floor.get('period', 'month')}" if floor.get("amount") else "not set"
    versions = "\n".join(f"- `{v['key']}`: {v.get('title', '')} (skills: "
                         f"{', '.join(i for s in v.get('skills') or [] for i in (s.get('items') or []))})"
                         for v in resume.get("versions") or [])
    fill = {
        "<<FACTS>>": facts_block(facts) + f"\n- Pay floor: {floor_txt}.",
        "<<NEVER>>": ", ".join(facts.get("never_mention") or []) or "(none)",
        "<<VERSIONS>>": versions,
        "<<REMOTE>>": facts.get("remote") or "remote",
        "<<LOCATION>>": (facts.get("contact") or {}).get("location") or "not stated",
        "<<HOURS>>": facts.get("hours") or "not stated",
        "<<TITLES>>": ", ".join(facts.get("target_titles") or []) or "the titles in their facts",
        "<<INTEREST>>": settings.get("interest") or "none set (score interest_fit 0)",
        "<<FIRST_KEY>>": (resume.get("versions") or [{"key": "general"}])[0]["key"],
    }
    for k, v in fill.items():
        template = template.replace(k, v)
    known = "\n".join(f"{norm_link(a.get('link', ''))} | {a.get('company', '')} | {a.get('role', '')}" for a in apps)
    return (f"{template}\n\nToday: {today}\nReturn at most {settings['max_leads']} ready or stretch leads.\n\n"
            f"Already known (skip these):\n{known or '(none)'}\n")


def parse_output(text: str) -> list:
    start = text.rfind("BEGIN_LEADS")
    end = text.find("END_LEADS", start + 1) if start >= 0 else -1
    if start < 0 or end < 0:
        raise ValueError("output markers missing")
    body = text[start + len("BEGIN_LEADS"):end].strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
        body = body.rsplit("```", 1)[0]
    data = json.loads(body)
    if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
        raise ValueError("output is not a list of objects")
    return data


def _fail(send_fn, code: int, msg: str) -> int:
    print(msg, file=sys.stderr)
    send_fn("Job finder stopped", msg)
    return code


def finder_main(root, settings: dict, claude: list, today: str, send_fn=send, disk=disk_ok) -> int:
    root = Path(root)
    try:
        facts = json.loads((root / "profile" / "facts.json").read_text())
        resume = json.loads((root / "profile" / "resume.json").read_text())
    except (OSError, ValueError):
        return _fail(send_fn, 6, "Your profile isn't ready. Run ./jobs resume first; no search was run.")
    if not disk(min_gb=10, path=str(root)):
        return _fail(send_fn, 2, "Less than 10 GB free on the Mac. Free some space; no search was run.")
    try:
        st = subprocess.run(claude + ["auth", "status"], capture_output=True, text=True, timeout=60)
        status = json.loads(st.stdout)
    except (subprocess.SubprocessError, ValueError, OSError):
        status = {}
    if not account_ok(status, settings.get("expected_email"), settings.get("config_dir")):
        return _fail(send_fn, 3, "Not signed in to the Claude account saved at setup. No search was run. "
                                 "Run ./jobs sweep once in Terminal to check.")
    conn = connect(settings["db_path"])
    try:
        template = (root / "prompts" / "finder-brief.md").read_text()
        prompt = build_prompt(template, facts, resume, settings, list_apps(conn), today)
        args = ["-p", prompt, "--model", "sonnet", "--tools", "WebSearch,WebFetch",
                "--allowedTools", "WebSearch,WebFetch", "--strict-mcp-config"]
        try:
            # Run from an empty folder so no local file (resume, profile, database) is in reach.
            with tempfile.TemporaryDirectory(prefix="jobfinder-") as empty:
                run = subprocess.run(claude + args, capture_output=True, text=True, timeout=CLAUDE_TIMEOUT, cwd=empty)
        except (subprocess.SubprocessError, OSError) as e:
            return _fail(send_fn, 4, f"The search did not finish ({type(e).__name__}).")
        if run.returncode != 0:
            return _fail(send_fn, 4, f"The search failed (exit {run.returncode}).")
        try:
            leads = parse_output(run.stdout)
        except ValueError as e:
            return _fail(send_fn, 5, f"Could not read the search results ({e}). Nothing was added.")
        versions = [v["key"] for v in resume.get("versions") or []]
        res = import_leads(conn, leads, today, settings["max_leads"], facts.get("never_mention") or [], versions)
        for label, reason in res["rejected"]:
            shown = "(name hidden)" if reason == "never-mention term" else label
            print(f"rejected: {shown}: {reason}")
        new = set(res["inserted"])
        bands = [a.get("band") for a in list_apps(conn) if a["id"] in new]
        r, s = bands.count("ready"), bands.count("stretch")
        n = r + s
        send_fn("Job finder", f"Finder: {n} new lead{'s' if n != 1 else ''} ({r} ready, {s} stretch)")
        print(f"inserted {len(new)}: {sorted(new)}")
        return 0
    finally:
        conn.close()

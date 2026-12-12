"""Check leads from the finder, score-band them and store the good ones.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .store import get_app, insert_app, list_apps

CRITERIA = ["years", "core_skills", "specialist_skills", "missing_must_haves", "location_hours", "pay", "interest_fit"]
REQUIRED = ["company", "role", "link", "checked", "evidence", "criteria", "score", "prep"]


def band_for(score: int) -> str:
    if score >= 10:
        return "ready"
    if score >= 7:
        return "stretch"
    return "skipped"


TRACKING_PREFIXES = ("utm_", "ref", "tracking", "trk", "gh_src", "source", "src", "lever-", "fbclid", "gclid")


def norm_link(url: str) -> str:
    p = urlsplit((url or "").strip())
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if p.port and p.port not in (80, 443):
        host = f"{host}:{p.port}"
    params = sorted((k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(TRACKING_PREFIXES))
    path = p.path.rstrip("/")
    if path.endswith("/apply"):
        path = path[: -len("/apply")]
    return urlunsplit((p.scheme.lower(), host, path, urlencode(params), ""))


def _key(company, role) -> str:
    return " ".join(str(company or "").casefold().split()) + "|" + " ".join(str(role or "").casefold().split())


def _never(terms):
    return [re.compile(r"(?<!\w)" + re.escape(t.strip()) + r"(?!\w)", re.IGNORECASE) for t in terms or [] if t and t.strip()]


def _strings(v):
    """Every string in a lead, each matched on its own (so a line break can't hide a term)."""
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield str(k)
            yield from _strings(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _strings(x)


def validate_lead(lead: dict, today: str, apps: list, never=(), versions=None):
    missing = [k for k in REQUIRED if k not in lead]
    if missing:
        return "missing fields: " + ", ".join(missing)
    if not str(lead["link"]).lower().startswith("https://"):
        return "link is not https"
    if not str(lead["evidence"]).strip():
        return "no evidence quote"
    if lead["checked"] != today:
        return f"checked {lead['checked']} is not today"
    crit = lead["criteria"]
    if not isinstance(crit, dict):
        return "criteria is not an object"
    for k in CRITERIA:
        v = crit.get(k)
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 2:
            return f"criterion {k} must be 0-2"
    if sum(crit[k] for k in CRITERIA) != lead["score"]:
        return "score does not match criteria"
    prep = lead["prep"]
    if not isinstance(prep, dict) or not prep.get("resume") or (versions and prep.get("resume") not in versions):
        return "prep.resume must be one of your resume versions: " + ", ".join(versions or ["(any)"])
    pats = _never(never)
    if pats and any(p.search(t) for t in _strings(lead) for p in pats):
        return "never-mention term"
    link = norm_link(lead["link"])
    key = _key(lead["company"], lead["role"])
    for a in apps:
        if a.get("link") and norm_link(a["link"]) == link:
            return "duplicate link"
        if _key(a.get("company"), a.get("role")) == key:
            return "duplicate company and role"
    return None


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def lead_to_app(lead: dict):
    id_ = ("lead-" + _slug(lead["company"]) + "-" + _slug(lead["role"]))[:80].strip("-")
    band = band_for(lead["score"])
    keep = ["company", "role", "link", "hours", "salary", "setup", "checked", "evidence",
            "criteria", "score", "reasons", "prep"]
    data = {k: lead[k] for k in keep if k in lead}
    data.update(status="skipped" if band == "skipped" else "lead", furthest="lead", origin="agent",
                found=lead["checked"], version=lead["prep"]["resume"], band=band)
    return id_, data


def import_leads(conn, leads: list, today: str, max_leads: int, never=(), versions=None) -> dict:
    out = {"inserted": [], "rejected": []}
    counted = 0
    for lead in leads:
        label = f"{lead.get('company', '?')} / {lead.get('role', '?')}" if isinstance(lead, dict) else "?"
        if not isinstance(lead, dict):
            out["rejected"].append([label, "not an object"])
            continue
        reason = validate_lead(lead, today, list_apps(conn), never, versions)
        if reason:
            out["rejected"].append([label, reason])
            continue
        id_, data = lead_to_app(lead)
        if get_app(conn, id_) is not None:
            out["rejected"].append([label, "id already exists"])
            continue
        if data["band"] != "skipped" and counted >= max_leads:
            out["rejected"].append([label, "daily cap"])
            continue
        if not insert_app(conn, id_, data):
            out["rejected"].append([label, "id already exists"])
            continue
        if data["band"] != "skipped":
            counted += 1
        out["inserted"].append(id_)
    return out

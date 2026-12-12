"""Checks on profile/facts.json and profile/resume.json.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json, re
from datetime import date

BANNED = ["spearheaded", "leveraged", "results-driven", "synergy", "dynamic", "passionate",
          "rockstar", "ninja", "cutting-edge", "proven track record", "go-getter", "detail-oriented"]
NUM = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def _nums(text):
    return {n.replace(",", "") for n in NUM.findall(text)}


def _work_numbers(facts):
    """Numbers the user gave about their work. Contact details, salary and start/end months don't count."""
    f = {k: v for k, v in facts.items() if k not in ("contact", "salary_floor", "name")}
    roles = []
    years = set()
    for r in facts.get("roles") or []:
        roles.append({k: v for k, v in r.items() if k not in ("start", "end")})
        for k in ("start", "end"):
            m = re.match(r"(\d{4})", str(r.get(k) or ""))
            if m:
                years.add(m.group(1))
    f["roles"] = roles
    return _nums(json.dumps(f, ensure_ascii=False)) | years


SUFFIXES = {"inc", "incorporated", "llc", "ltd", "limited", "co", "corp", "corporation", "company",
            "gmbh", "pty", "plc", "sa", "bv", "ag", "pte", "pvt", "private", "group"}
NOT_CLAIMS = re.compile(r"\b24\s*[/x]\s*7\b", re.IGNORECASE)


def company_key(name):
    words = re.findall(r"[^\W_]+", str(name or "").lower())
    while words and words[-1] in SUFFIXES:
        words.pop()
    return " ".join(words)


def _term(t):
    return re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", re.IGNORECASE)


def validate_facts(d):
    errs = []
    if not d.get("name"):
        errs.append("facts: name is missing")
    if not (d.get("contact") or {}).get("email"):
        errs.append("facts: contact email is missing")
    roles = d.get("roles") or []
    if not roles:
        errs.append("facts: add at least one job under roles")
    for i, r in enumerate(roles, 1):
        for k in ("company", "title", "start"):
            if not r.get(k):
                errs.append(f"facts: job {i} needs a {k}")
        if r.get("start") and not re.fullmatch(r"\d{4}-\d{2}", r["start"]):
            errs.append(f"facts: job {i} start must look like 2019-03")
    return errs


def _texts(version, contact):
    s_ = lambda x: str(x) if x is not None else ""  # noqa: E731
    l_ = lambda x: [s_(i) for i in x] if isinstance(x, list) else []  # noqa: E731
    yield s_(version.get("title")), "title"
    yield s_(version.get("summary")), "summary"
    for s in version.get("skills") or []:
        yield " ".join([s_(s.get("label"))] + l_(s.get("items"))), "skills"
    for r in version.get("roles") or []:
        where = s_(r.get("company")) or "a job"
        yield " ".join(s_(r.get(k)) for k in ("company", "title", "location", "dates")), where
        for b in l_(r.get("bullets")):
            yield b, where
    for p in version.get("projects") or []:
        yield " ".join([s_(p.get("name")), s_(p.get("note"))] + l_(p.get("bullets"))), "projects"
    for x in l_(version.get("certifications")) + l_(version.get("education")):
        yield x, "education"


def validate_resume(resume, facts):
    errs, warns = [], []
    known_nums = _work_numbers(facts)
    companies = {company_key(r.get("company")) for r in facts.get("roles") or []}
    never = [_term(t.strip()) for t in facts.get("never_mention") or [] if t and t.strip()]
    contact = resume.get("contact") or {}
    contact_text = " ".join(str(v) for v in contact.values())
    for t in never:
        if t.search(contact_text):
            errs.append("never-mention term found in contact details")
    if not resume.get("versions"):
        errs.append("resume has no versions; run ./jobs resume to draft them")
    for v in resume.get("versions") or []:
        key = v.get("key", "?")
        if not v.get("roles"):
            errs.append(f"{key}: has no jobs")
        for r in v.get("roles") or []:
            if company_key(r.get("company")) not in companies:
                errs.append(f"{key}: company '{r.get('company')}' is not in your facts")
        for text, where in _texts(v, contact):
            low = text.lower()
            for t in never:
                if t.search(text):
                    errs.append(f"{key}: never-mention term found in {where}")
            for n in sorted(_nums(NOT_CLAIMS.sub(" ", text))):
                if n not in known_nums:
                    errs.append(f"{key}: the number {n} in {where} is not in your facts")
            for b in BANNED:
                if b in low:
                    warns.append(f"{key}: '{b}' in {where} sounds generated; say what you did instead")
    return errs, warns


def page_limit(facts, today=None):
    today = today or date.today()
    starts = [r["start"] for r in facts.get("roles", []) if re.fullmatch(r"\d{4}-\d{2}", r.get("start", ""))]
    if not starts:
        return 1
    y, m = map(int, min(starts).split("-"))
    months = (today.year - y) * 12 + (today.month - m)
    return 2 if months >= 120 else 1

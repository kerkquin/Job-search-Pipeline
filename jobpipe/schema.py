"""Checks on profile/facts.json and profile/resume.json.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json, re
from datetime import date

BANNED = ["spearheaded", "leveraged", "results-driven", "synergy", "dynamic", "passionate",
          "rockstar", "ninja", "cutting-edge", "proven track record", "go-getter", "detail-oriented"]
NUM = re.compile(r"\d+(?:\.\d+)?")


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
    yield version.get("title", ""), "title"
    yield version.get("summary", ""), "summary"
    for s in version.get("skills", []):
        yield " ".join([s.get("label", "")] + s.get("items", [])), "skills"
    for r in version.get("roles", []):
        yield " ".join([r.get("company", ""), r.get("title", ""), r.get("location", ""), r.get("dates", "")]), r.get("company", "")
        for b in r.get("bullets", []):
            yield b, r.get("company", "")
    for p in version.get("projects", []):
        yield " ".join([p.get("name", ""), p.get("note", "")] + p.get("bullets", [])), "projects"
    for x in version.get("certifications", []) + version.get("education", []):
        yield x, "education"


def validate_resume(resume, facts):
    errs, warns = [], []
    facts_text = json.dumps(facts, ensure_ascii=False)
    known_nums = set(NUM.findall(facts_text))
    companies = {r.get("company", "").lower() for r in facts.get("roles", [])}
    never = [t.lower() for t in facts.get("never_mention", []) if t.strip()]
    contact = resume.get("contact") or {}
    contact_text = " ".join(str(v) for v in contact.values())
    for t in never:
        if t in contact_text.lower():
            errs.append("never-mention term found in contact details")
    for v in resume.get("versions", []):
        key = v.get("key", "?")
        if not v.get("roles"):
            errs.append(f"{key}: has no jobs")
        for r in v.get("roles", []):
            if r.get("company", "").lower() not in companies:
                errs.append(f"{key}: company '{r.get('company')}' is not in your facts")
        for text, where in _texts(v, contact):
            low = text.lower()
            for t in never:
                if t in low:
                    errs.append(f"{key}: never-mention term found in {where}")
            for n in NUM.findall(text):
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

"""./jobs: the job search pipeline command.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import argparse, json, subprocess, sys
from pathlib import Path

from jobpipe import checks, interview, render, schema

ROOT = Path(__file__).resolve().parent.parent


def cmd_check(args, root, deps):
    print("Checking what the pipeline needs:")
    return 0 if checks.report(deps()) else 1


def cmd_resume(args, root, deps):
    root = Path(root)
    profile, out = root / "profile", root / "resume"
    results = deps()
    if args.render_only:
        results = [c for c in results if c.name not in ("Claude Code", "Claude sign-in")]
    if not all(c.ok for c in results):
        checks.report(results)
        return 1
    if not args.render_only:
        if args.from_file:
            src = Path(args.from_file).expanduser()
            if not src.is_file():
                print(f"Can't find {src}. Check the path (tip: drag the file into Terminal).")
                return 2
            try:
                txt = interview.import_old_resume(src, profile)
            except (ValueError, OSError, subprocess.CalledProcessError) as e:
                print(f"Couldn't read your old resume: {e}")
                return 2
            if not txt.read_text(errors="replace").strip():
                print("Your old resume has no readable text (maybe a scanned image). Claude will ask you everything instead.")
        updating = (profile / "facts.json").exists()
        subprocess.call(interview.command(root, updating), cwd=root)
    try:
        facts = json.load(open(profile / "facts.json", encoding="utf-8"))
        resume = json.load(open(profile / "resume.json", encoding="utf-8"))
    except FileNotFoundError as e:
        print(f"Not finished yet: {Path(e.filename).name} is missing. Run ./jobs resume again to continue.")
        return 2
    except json.JSONDecodeError as e:
        print(f"A profile file is damaged ({e}). Run ./jobs resume and ask Claude to fix it.")
        return 2
    errs = schema.validate_facts(facts)
    r_errs, warns = schema.validate_resume(resume, facts)
    errs += r_errs
    for w in warns:
        print("  note: " + w)
    if errs:
        print("Fix these before building (run ./jobs resume and tell Claude):")
        for e in errs:
            print("  - " + e)
        return 2
    limit = schema.page_limit(facts)
    problems = []
    for v in resume["versions"]:
        try:
            pdf = render.build(profile / "resume.json", out, v["key"])
        except render.RenderError as e:
            print("Could not build: " + str(e))
            return 2
        p = render.check_pdf(pdf, limit, resume, v)
        problems += p
        print(("  ready  " if not p else "  check  ") + str(pdf.with_suffix(".docx").relative_to(root)) + "  +  .pdf")
        for x in p:
            print("     - " + x)
    return 2 if problems else 0


def main(argv=None, root=ROOT, deps=checks.run):
    ap = argparse.ArgumentParser(prog="./jobs", description="Job search pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="check that everything is installed")
    r = sub.add_parser("resume", help="interview, then build your resumes")
    r.add_argument("--from", dest="from_file", help="your old resume (PDF, Word or text) to start from")
    r.add_argument("--render-only", action="store_true", help="skip the interview; rebuild from profile/")
    args = ap.parse_args(argv)
    return {"check": cmd_check, "resume": cmd_resume}[args.cmd](args, root, deps)


if __name__ == "__main__":
    sys.exit(main())

"""./jobs: the job search pipeline command.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import argparse, json, os, shutil, subprocess, sys, time, urllib.request, webbrowser
from datetime import date
from pathlib import Path

from jobpipe import agents, checks, finder, guards, interview, notify, profile, render, schema, settings
from jobpipe.server import make_server
from jobpipe.store import connect, list_apps

TOKEN_ITEM = "job-pipeline-claude-token"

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


def _profile_ready(root):
    if (Path(root) / "profile" / "facts.json").exists() and (Path(root) / "profile" / "resume.json").exists():
        return True
    print("Your profile isn't ready yet. Run ./jobs resume first.")
    return False


def confirm_account(root, claude_path, ask=input, run=None):
    """Show which Claude account is signed in and save it only if the user says yes."""
    run = run or subprocess.run
    try:
        st = json.loads(run([claude_path, "auth", "status"], capture_output=True, text=True, timeout=60).stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        st = {}
    if not st.get("loggedIn") or not st.get("email"):
        print("Claude isn't signed in. Run: claude   then type /login")
        return False
    print(f"Signed in to Claude as {st['email']} (settings folder {st.get('configDirectory')}).")
    if ask("Use this account for your job searches? [y/N] ").strip().lower() not in ("y", "yes"):
        print("Nothing saved. Sign in to the account you want, then run ./jobs sweep again.")
        return False
    settings.save(root, {"expected_email": st["email"], "config_dir": st.get("configDirectory"), "claude_path": claude_path})
    return True


def cmd_sweep(args, root, deps, ask=input):
    root = Path(root)
    if not _profile_ready(root):
        return 6
    s = settings.load(root)
    if args.scheduled:
        guards.prune_logs(str(root / "logs"))
        token = subprocess.run(["security", "find-generic-password", "-s", TOKEN_ITEM, "-w"],
                               capture_output=True, text=True).stdout.strip()
        if token:
            os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = token
        if s.get("config_dir"):
            os.environ["CLAUDE_CONFIG_DIR"] = s["config_dir"]
        return finder.finder_main(root, s, [s.get("claude_path") or "claude"], date.today().isoformat())
    claude = shutil.which("claude")
    if not claude:
        print("Claude Code isn't installed. See ./setup.")
        return 1
    try:
        st = json.loads(subprocess.run([claude, "auth", "status"], capture_output=True, text=True, timeout=60).stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        st = {}
    if not finder.account_ok(st, s.get("expected_email"), s.get("config_dir")):
        if s.get("expected_email"):
            print(f"Your searches are set to run on {s['expected_email']}, but Claude is signed in to something else.")
        if not confirm_account(root, claude, ask=ask):
            return 3
    s = settings.load(root)
    print("Searching. This usually takes 5 to 25 minutes...")
    return finder.finder_main(root, s, [claude], date.today().isoformat(), send_fn=lambda t, b: print(f"{t}: {b}"))


def _token_works(token, s):
    env = dict(os.environ, CLAUDE_CODE_OAUTH_TOKEN=token)
    if s.get("config_dir"):
        env["CLAUDE_CONFIG_DIR"] = s["config_dir"]
    try:
        r = subprocess.run([s.get("claude_path") or "claude", "-p", "Reply with exactly: TOKEN_OK", "--model", "haiku",
                            "--tools", ""], capture_output=True, text=True, timeout=120, env=env)
        return "TOKEN_OK" in r.stdout
    except (OSError, subprocess.SubprocessError):
        return False


TOKEN_STEPS = f"""To run on its own, the pipeline needs a long-lived Claude sign-in key (a token).
Do this in Terminal, not inside Claude:
  1. claude setup-token          (approve in the browser, then select the whole sk-ant-... line and press Cmd+C)
  2. security add-generic-password -s {TOKEN_ITEM} -a "$USER" -w "$(pbpaste)"
  3. echo -n | pbcopy            (clears the clipboard)
Then run ./jobs auto on again. The token stays in your Mac's Keychain; it is never printed or saved here."""


def auto_on(root, run=subprocess.run, install=agents.install, token_works=_token_works):
    root = Path(root)
    if not _profile_ready(root):
        return 1
    s = settings.load(root)
    if not s.get("expected_email"):
        print("Run ./jobs sweep once first, so the pipeline knows which Claude account to use.")
        return 1
    if not guards.disk_ok(min_gb=10, path=str(root)):
        print("Less than 10 GB free. Free some space first.")
        return 1
    r = run(["security", "find-generic-password", "-s", TOKEN_ITEM, "-w"], capture_output=True, text=True)
    token = (r.stdout or "").strip()
    if r.returncode != 0 or not token:
        print(TOKEN_STEPS)
        return 1
    if not token_works(token, s):
        print("The saved token didn't work. Delete it and make a new one:\n"
              f"  security delete-generic-password -s {TOKEN_ITEM}\n" + TOKEN_STEPS)
        return 1
    install(root, sys.executable, claude_path=s.get("claude_path"))
    print(f"On. The board runs at http://localhost:{s['port']}, the search runs every day at 7:00,\n"
          "and reminders are checked every 15 minutes. Turn it all off with: ./jobs auto off")
    return 0


def cmd_auto(args, root, deps):
    if args.state == "off":
        agents.uninstall()
        print("Off. The board, the daily search and the reminders are stopped and won't come back after a restart.")
        return 0
    return auto_on(root)


def cmd_status(args, root, deps):
    root = Path(root)
    s = settings.load(root)
    ready = (root / "profile" / "resume.json").exists()
    print(f"Profile: {'ready' if ready else 'not yet (run ./jobs resume)'}")
    print(f"Claude account for searches: {s.get('expected_email') or 'not chosen yet (run ./jobs sweep)'}")
    for n, st in agents.states().items():
        print(f"Background {n}: {st}")
    if Path(s["db_path"]).exists():
        conn = connect(s["db_path"])
        try:
            apps = list_apps(conn)
        finally:
            conn.close()
        print(f"Board: {sum(a.get('status') == 'lead' for a in apps)} new leads, "
              f"{sum(a.get('status') not in ('lead', 'skipped', 'dismissed') for a in apps)} applications")
    logs = sorted((root / "logs").glob("sweep*.log")) if (root / "logs").exists() else []
    if logs:
        last = [l for l in logs[-1].read_text(errors="replace").splitlines() if l.strip()][-1:]
        print("Last search: " + (last[0] if last else "(no output)"))
    return 0


def _server(root, s):
    return make_server(s["port"], s["db_path"], str(Path(root) / "web"), profile=lambda: {"versions": profile.versions(root)})


def _port_busy(s):
    print(f"Port {s['port']} is in use by another program. Pick another number and set it as "
          f'"port" in profile/config.json, for example: "port": 8766')
    return 1


def cmd_board(args, root, deps):
    s = settings.load(root)
    url = f"http://localhost:{s['port']}"
    try:
        urllib.request.urlopen(url + "/api/apps", timeout=2)
        webbrowser.open(url)
        print(f"Board: {url}")
        return 0
    except OSError:
        pass
    try:
        srv = _server(root, s)
    except OSError:
        return _port_busy(s)
    print(f"Board: {url}  (press Ctrl+C to stop; ./jobs auto on keeps it running for you)")
    webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def cmd_serve(args, root, deps):
    s = settings.load(root)
    try:
        srv = _server(root, s)
    except OSError:
        time.sleep(60)  # launchd restarts this; wait so the log doesn't fill up
        return _port_busy(s)
    srv.serve_forever()
    return 0


def cmd_notify(args, root, deps):
    return notify.notify_main(settings.load(root))


def main(argv=None, root=ROOT, deps=checks.run):
    ap = argparse.ArgumentParser(prog="./jobs", description="Job search pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="{check,resume,sweep,board,auto,status}")
    sub.add_parser("check", help="check that everything is installed")
    r = sub.add_parser("resume", help="interview, then build your resumes")
    r.add_argument("--from", dest="from_file", help="your old resume (PDF, Word or text) to start from")
    r.add_argument("--render-only", action="store_true", help="skip the interview; rebuild from profile/")
    sw = sub.add_parser("sweep", help="search for jobs now and add them to your board")
    sw.add_argument("--scheduled", action="store_true", help=argparse.SUPPRESS)
    sub.add_parser("board", help="open your job board")
    au = sub.add_parser("auto", help="turn the daily search, board and reminders on or off")
    au.add_argument("state", choices=["on", "off"])
    sub.add_parser("status", help="what's set up and running")
    sub.add_parser("serve")
    sub.add_parser("notify")
    args = ap.parse_args(argv)
    return {"check": cmd_check, "resume": cmd_resume, "sweep": cmd_sweep, "board": cmd_board, "auto": cmd_auto,
            "status": cmd_status, "serve": cmd_serve, "notify": cmd_notify}[args.cmd](args, root, deps)


if __name__ == "__main__":
    sys.exit(main())

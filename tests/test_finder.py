import contextlib, io, json, os, shutil, sys, tempfile, unittest
from pathlib import Path

from jobpipe.finder import account_ok, build_prompt, finder_main, parse_output
from jobpipe.store import connect, list_apps
from tests.test_importer import good_lead

TODAY = "2026-12-12"
ROOT = Path(__file__).resolve().parent.parent
FAKE = [sys.executable, str(ROOT / "tests" / "fake_claude.py")]
OK = {"loggedIn": True, "email": "me@example.com", "configDirectory": "/Users/k/.claude", "authMethod": "claude.ai"}
FACTS = json.load(open(ROOT / "examples" / "facts.json"))
RESUME = json.load(open(ROOT / "examples" / "resume.json"))


class AccountTest(unittest.TestCase):
    def test_email_must_match(self):
        self.assertTrue(account_ok(OK, "ME@example.com", "/Users/k/.claude"))
        self.assertFalse(account_ok(OK | {"email": "other@example.com"}, "me@example.com", "/Users/k/.claude"))
        self.assertFalse(account_ok(OK, None, "/Users/k/.claude"))
        self.assertFalse(account_ok(OK, "me@example.com", None))  # nothing recorded: refuse

    def test_config_dir_must_be_the_one_recorded(self):
        self.assertTrue(account_ok(OK | {"configDirectory": "/Users/k/.claude-work"}, "me@example.com", "/Users/k/.claude-work"))
        self.assertFalse(account_ok(OK | {"configDirectory": "/Users/k/.claude-work"}, "me@example.com", "/Users/k/.claude"))
        self.assertFalse(account_ok(OK, "me@example.com", "/Users/k/.claude-work"))

    def test_token_mode_needs_recorded_dir(self):
        tok = {"loggedIn": True, "authMethod": "oauth_token", "configDirectory": "/Users/k/.claude"}
        self.assertTrue(account_ok(tok, "me@example.com", "/Users/k/.claude"))
        self.assertFalse(account_ok(tok | {"email": "x@example.com"}, "me@example.com", "/Users/k/.claude"))
        self.assertFalse(account_ok(tok | {"authMethod": "api_key"}, "me@example.com", "/Users/k/.claude"))

    def test_not_logged_in(self):
        self.assertFalse(account_ok(OK | {"loggedIn": False}, "me@example.com", "/Users/k/.claude"))


class PromptTest(unittest.TestCase):
    def prompt(self, apps=()):
        t = (ROOT / "prompts" / "finder-brief.md").read_text()
        return build_prompt(t, FACTS, RESUME, {"max_leads": 8, "interest": "fintech"}, list(apps), TODAY)

    def test_fills_every_placeholder_from_the_profile(self):
        p = self.prompt()
        self.assertNotIn("<<", p)
        for s in ("Senior QA Engineer", "QA Automation Engineer", "Playwright", "Contoso Freelance", "fintech",
                  "Austin, Texas, USA", "Remote only", "US Central business hours", "90000 USD per year",
                  "`general`", "`automation`", "Today: 2026-12-12", "at most 8"):
            self.assertIn(s, p, s)

    def test_contact_details_stay_out(self):
        p = self.prompt()
        for s in ("alex.rivera@example.com", "555 010 2030", "linkedin.com/in/example"):
            self.assertNotIn(s, p)

    def test_known_links_listed(self):
        p = self.prompt([{"company": "Northwind Labs", "role": "QA", "link": "https://x.com/a/"}])
        self.assertIn("https://x.com/a | Northwind Labs | QA", p)

    def test_brief_keeps_the_strict_rules(self):
        t = (ROOT / "prompts" / "finder-brief.md").read_text()
        for s in ("applicantLocationRequirements", "employer's own job page", "more than 30 days ago",
                  "pay to apply", "160 hours a month", '"apply_steps": "..."'):
            self.assertIn(s, t)


class ParseTest(unittest.TestCase):
    def test_extracts_last_block_and_strips_fences(self):
        self.assertEqual(parse_output("say BEGIN_LEADS and END_LEADS\nBEGIN_LEADS\n```json\n[{\"a\": 1}]\n```\nEND_LEADS"), [{"a": 1}])

    def test_rejects_non_list(self):
        with self.assertRaises(ValueError):
            parse_output("BEGIN_LEADS\n{}\nEND_LEADS")


class FinderRunTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "profile").mkdir()
        (self.root / "prompts").mkdir()
        shutil.copy(ROOT / "prompts" / "finder-brief.md", self.root / "prompts")
        for f in ("facts.json", "resume.json"):
            shutil.copy(ROOT / "examples" / f, self.root / "profile" / f)
        self.settings = {"db_path": str(self.root / "data" / "board.sqlite"), "max_leads": 8,
                         "expected_email": "me@example.com", "config_dir": "/Users/k/.claude", "interest": ""}
        self.log, self.out = self.root / "fake.log", self.root / "out.txt"
        os.environ.update(FAKE_EMAIL="me@example.com", FAKE_LOG=str(self.log), FAKE_OUTPUT=str(self.out),
                          FAKE_CONFIG_DIR="/Users/k/.claude", FAKE_AUTH="claude.ai")
        self.sent = []

    def run_finder(self, output, **kw):
        self.out.write_text(output)
        return finder_main(self.root, self.settings, FAKE, TODAY, send_fn=lambda t, b: self.sent.append((t, b)), **kw)

    def called(self):
        return self.log.exists() and "called -p" in self.log.read_text()

    def test_end_to_end(self):
        leads = [good_lead(11, n=1), good_lead(8, n=2), good_lead(11, n=3, link="http://bad.example.com/x")]
        self.assertEqual(self.run_finder("BEGIN_LEADS\n" + json.dumps(leads) + "\nEND_LEADS"), 0)
        self.assertEqual(len(list_apps(connect(self.settings["db_path"]))), 2)
        self.assertEqual(self.sent[-1][1], "Finder: 2 new leads (1 ready, 1 stretch)")

    def test_wrong_account_stops_before_search(self):
        os.environ["FAKE_EMAIL"] = "company@example.com"
        self.assertEqual(self.run_finder("BEGIN_LEADS\n[]\nEND_LEADS"), 3)
        self.assertFalse(self.called())

    def test_low_disk(self):
        self.assertEqual(self.run_finder("BEGIN_LEADS\n[]\nEND_LEADS", disk=lambda **k: False), 2)
        self.assertFalse(self.called())

    def test_garbled_output_inserts_nothing(self):
        self.assertEqual(self.run_finder("BEGIN_LEADS\n[{\"company\": \n"), 5)
        self.assertEqual(list_apps(connect(self.settings["db_path"])), [])

    def test_missing_profile_explains(self):
        (self.root / "profile" / "resume.json").unlink()
        self.assertEqual(self.run_finder("BEGIN_LEADS\n[]\nEND_LEADS"), 6)
        self.assertFalse(self.called())
        self.assertIn("./jobs resume", self.sent[-1][1])

    def test_tools_locked_down_and_empty_cwd(self):
        self.run_finder("BEGIN_LEADS\n[]\nEND_LEADS")
        lines = self.log.read_text().splitlines()
        args = json.loads(next(l for l in lines if l.startswith("ARGS "))[5:])
        cwd = json.loads(next(l for l in lines if l.startswith("CWD "))[4:])
        self.assertEqual(args[args.index("--tools") + 1], "WebSearch,WebFetch")
        self.assertIn("--strict-mcp-config", args)
        self.assertEqual(cwd["files"], [])

    def test_never_mention_lead_rejected_and_name_hidden(self):
        lead = good_lead(11, n=7, company="Contoso Freelance")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            self.run_finder("BEGIN_LEADS\n" + json.dumps([lead]) + "\nEND_LEADS")
        self.assertNotIn("contoso", buf.getvalue().lower())
        self.assertIn("never-mention", buf.getvalue())
        self.assertEqual(list_apps(connect(self.settings["db_path"])), [])

    def test_unknown_resume_version_rejected(self):
        lead = good_lead(11, n=8)
        lead["prep"]["resume"] = "master"
        self.run_finder("BEGIN_LEADS\n" + json.dumps([lead]) + "\nEND_LEADS")
        self.assertEqual(list_apps(connect(self.settings["db_path"])), [])


if __name__ == "__main__":
    unittest.main()

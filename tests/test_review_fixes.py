import copy, json, os, subprocess, tempfile, unittest
from pathlib import Path

from jobpipe import checks, cli, interview, render, schema

ROOT = Path(__file__).resolve().parent.parent
FACTS = json.load(open(ROOT / "examples" / "facts.json"))
RESUME = json.load(open(ROOT / "examples" / "resume.json"))
OK = lambda: [checks.Check("x", True, "")]  # noqa: E731


def errs_with(text):
    r = copy.deepcopy(RESUME)
    r["versions"][0]["roles"][0]["bullets"].append(text)
    return schema.validate_resume(r, FACTS)[0]


class Important1InterviewLockedDown(unittest.TestCase):
    def test_session_is_restricted(self):
        cmd = interview.command(ROOT)
        for flag in ("--restricted", "--strict-mcp-config"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "Read,Edit,Write")
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "manual")
        self.assertIn("Read(./profile/**)", cmd)
        self.assertNotIn("Read", cmd[cmd.index("--allowedTools") + 1:cmd.index("--disallowedTools")])


class Important2NumbersComeFromWork(unittest.TestCase):
    def test_numbers_from_contact_salary_or_months_are_not_proof(self):
        for bad in ("Cut test time by 10%.", "Ran 555 test cases.", "Saved 90000 USD."):
            self.assertTrue(errs_with(bad), bad)

    def test_years_and_real_numbers_still_pass(self):
        self.assertEqual(errs_with("Led a team of 5 testers in 2019."), [])

    def test_thousands_separator_is_the_same_number(self):
        f = copy.deepcopy(FACTS)
        f["roles"][0]["did"].append("Wrote 1,200 test cases")
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["bullets"].append("Wrote 1200 test cases.")
        self.assertEqual(schema.validate_resume(r, f)[0], [])


class Important3PlainMessages(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "profile").mkdir()
        (self.root / "prompts").mkdir()
        (self.root / "prompts" / "resume-interview.md").write_text("x")

    def test_missing_old_resume_file(self):
        self.assertEqual(cli.main(["resume", "--from", "/nope/old.pdf"], root=self.root, deps=OK), 2)

    def test_unsupported_old_resume_type(self):
        p = self.root / "old.png"
        p.write_text("x")
        self.assertEqual(cli.main(["resume", "--from", str(p)], root=self.root, deps=OK), 2)

    def test_nulls_do_not_crash_validation(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["location"] = None
        r["versions"][0]["skills"][0]["items"] = None
        schema.validate_resume(r, FACTS)

    def test_no_versions_is_an_error(self):
        for r in ({"contact": RESUME["contact"]}, dict(RESUME, versions=[])):
            self.assertTrue(any("version" in e for e in schema.validate_resume(r, FACTS)[0]))


class Important4NoStalePdf(unittest.TestCase):
    def test_old_pdf_removed_before_convert(self):
        d = Path(tempfile.mkdtemp())
        p = d / "resume.json"
        p.write_text(json.dumps(RESUME))
        stale = d / (render.file_stem(RESUME, RESUME["versions"][0]) + ".pdf")
        stale.write_text("old")
        seen = {}

        def fake_run(cmd, **kw):
            if cmd[0] == "node":
                Path(cmd[-1]).write_text("docx")
            else:
                seen["stale_exists_during_convert"] = stale.exists()
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with self.assertRaises(render.RenderError):
            render.build(p, d, "general", run=fake_run)
        self.assertFalse(seen["stale_exists_during_convert"])


class Important5HookScansPushedCommits(unittest.TestCase):
    def test_hook_scans_commit_diffs(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        from privacy_scan import scan_push
        repo = Path(tempfile.mkdtemp())
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
        g("init", "-q"); g("config", "user.email", "t@example.com"); g("config", "user.name", "T")
        (repo / "a.txt").write_text("worked at Acme\n"); g("add", "."); g("commit", "-qm", "one")
        (repo / "a.txt").write_text("clean\n"); g("commit", "-qam", "two")
        head = g("rev-parse", "HEAD")
        stdin = f"refs/heads/main {head} refs/heads/main {'0' * 40}\n"
        self.assertTrue(scan_push(stdin, ["acme"], cwd=str(repo)))
        self.assertEqual(scan_push(stdin, ["globex"], cwd=str(repo)), [])


class MinorFixes(unittest.TestCase):
    def test_short_never_mention_uses_word_boundaries(self):
        f = copy.deepcopy(FACTS)
        f["never_mention"] = ["QA"]
        r = copy.deepcopy(RESUME)
        for v in r["versions"]:
            v["title"] = v["title"].replace("QA", "Quality")
            v["summary"] = v["summary"].replace("QA", "quality")
            for ro in v["roles"]:
                ro["title"] = ro["title"].replace("QA", "Quality")
        self.assertEqual([e for e in schema.validate_resume(r, f)[0] if "never" in e], [])
        f["never_mention"] = ["AI"]
        self.assertEqual([e for e in schema.validate_resume(RESUME, f)[0] if "never" in e], [])  # "maintained"-style words

    def test_unreadable_page_count_is_a_problem(self):
        self.assertTrue(render.pages_problem(None, 1))


if __name__ == "__main__":
    unittest.main()

import json, os, shutil, tempfile, unittest
from pathlib import Path

from jobpipe import checks, cli, interview

ROOT = Path(__file__).resolve().parent.parent
OK = lambda: [checks.Check("x", True, "")]  # noqa: E731
HAVE = shutil.which("soffice") and (ROOT / "node_modules" / "docx").is_dir() and shutil.which("pdfinfo")


class InterviewCommandTest(unittest.TestCase):
    def test_tools_are_limited_to_profile(self):
        cmd = interview.command(ROOT)
        self.assertEqual(cmd[0], "claude")
        self.assertIn("Write(./profile/**)", cmd)
        self.assertIn("Bash", cmd[cmd.index("--disallowedTools"):])
        self.assertNotIn("Bash", cmd[cmd.index("--allowedTools"):cmd.index("--disallowedTools")])
        self.assertIn("Never invent anything", cmd[cmd.index("--append-system-prompt") + 1])

    def test_import_converts_pdf_to_text(self):
        d = tempfile.mkdtemp()
        calls = []
        interview.import_old_resume("/x/old.pdf", d, run=lambda c, check: calls.append(c))
        self.assertEqual(calls[0][0], "pdftotext")
        self.assertTrue(calls[0][-1].endswith("old-resume.txt"))

    def test_import_rejects_images(self):
        with self.assertRaises(ValueError):
            interview.import_old_resume("/x/old.png", tempfile.mkdtemp())


class RenderOnlyTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for sub in ("render", "node_modules"):
            os.symlink(ROOT / sub, self.root / sub)
        (self.root / "profile").mkdir()
        for f in ("facts.json", "resume.json"):
            shutil.copy(ROOT / "examples" / f, self.root / "profile" / f)

    @unittest.skipUnless(HAVE, "needs LibreOffice, poppler and npm install")
    def test_builds_four_files(self):
        self.assertEqual(cli.main(["resume", "--render-only"], root=self.root, deps=OK), 0)
        self.assertEqual(len(list((self.root / "resume").glob("*.*"))), 4)

    def test_invented_number_stops_the_build(self):
        p = self.root / "profile" / "resume.json"
        r = json.loads(p.read_text())
        r["versions"][0]["summary"] += " Saved 99 hours."
        p.write_text(json.dumps(r))
        self.assertEqual(cli.main(["resume", "--render-only"], root=self.root, deps=OK), 2)

    def test_missing_profile_explains(self):
        (self.root / "profile" / "resume.json").unlink()
        self.assertEqual(cli.main(["resume", "--render-only"], root=self.root, deps=OK), 2)

    def test_failed_checks_stop_early(self):
        bad = lambda: [checks.Check("LibreOffice", False, "brew install --cask libreoffice")]  # noqa: E731
        self.assertEqual(cli.main(["resume", "--render-only"], root=self.root, deps=bad), 1)


if __name__ == "__main__":
    unittest.main()

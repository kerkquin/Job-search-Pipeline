import io, contextlib, json, os, socket, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock

from jobpipe import agents, cli, settings
from jobpipe.importer import validate_lead
from tests.test_importer import good_lead
from tests.test_agents_cli import Recorder

ROOT = Path(__file__).resolve().parent.parent


class NeverMentionWhitespaceTest(unittest.TestCase):
    def test_term_after_newline_or_tab_is_rejected(self):
        for sep in ("\n", "\t", "\r\n"):
            lead = good_lead(11, n=1)
            lead["prep"]["note"] = f"Hi.{sep}Contoso Freelance taught me a lot."
            self.assertEqual(validate_lead(lead, lead["checked"], [], ["Contoso Freelance"]), "never-mention term", repr(sep))

    def test_term_in_nested_answers(self):
        lead = good_lead(11, n=2)
        lead["prep"]["answers"] = ["Q?\nContoso Freelance"]
        self.assertEqual(validate_lead(lead, lead["checked"], [], ["Contoso Freelance"]), "never-mention term")


class PortInUseTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.sock = socket.socket(); self.sock.bind(("127.0.0.1", 0)); self.sock.listen(1)
        settings.save(self.root, {"port": self.sock.getsockname()[1]})

    def tearDown(self):
        self.sock.close()

    def test_board_and_serve_explain_instead_of_traceback(self):
        for cmd in ("board", "serve"):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf), \
                    mock.patch("webbrowser.open"), mock.patch("time.sleep"):
                code = cli.main([cmd], root=self.root)
            self.assertEqual(code, 1, cmd)
            self.assertIn("in use by another program", buf.getvalue())


class ReconfirmAccountTest(unittest.TestCase):
    def test_interactive_sweep_offers_to_switch_account(self):
        root = Path(tempfile.mkdtemp()); (root / "profile").mkdir()
        for f in ("facts.json", "resume.json"):
            (root / "profile" / f).write_text((ROOT / "examples" / f).read_text())
        settings.save(root, {"expected_email": "old@example.com", "config_dir": "/Users/k/.claude"})
        status = json.dumps({"loggedIn": True, "email": "new@example.com", "configDirectory": "/Users/k/.claude"})
        asked = []
        with mock.patch("shutil.which", return_value="/x/claude"), \
                mock.patch("subprocess.run", Recorder({"/x/claude auth": (status, 0)})), \
                mock.patch("jobpipe.finder.finder_main", return_value=0):
            code = cli.cmd_sweep(
                type("A", (), {"scheduled": False})(), root, None, ask=lambda q: asked.append(q) or "y")
        self.assertEqual(code, 0)
        self.assertTrue(asked)
        self.assertEqual(settings.load(root)["expected_email"], "new@example.com")


class PlistPathTest(unittest.TestCase):
    def test_claude_folder_is_on_path(self):
        p = agents.plist("sweep", "/tmp/r", "/usr/bin/python3", claude_path="/Users/k/.nvm/versions/node/v22/bin/claude")
        self.assertIn("/Users/k/.nvm/versions/node/v22/bin:", p)


class ReadmeTokenClaimTest(unittest.TestCase):
    def test_readme_is_honest_about_token_mode(self):
        r = (ROOT / "README.md").read_text()
        self.assertIn("same Claude account", r)
        self.assertNotIn("checks it is signed in to the account you chose, and stops if it isn't", r)

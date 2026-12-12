import json, os, plistlib, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

from jobpipe import agents, cli, profile, settings

ROOT = Path(__file__).resolve().parent.parent


class Recorder:
    def __init__(self, outputs=None):
        self.calls, self.outputs = [], outputs or {}

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        key = " ".join(cmd[:2])
        out, code = self.outputs.get(key, ("", 0))
        return subprocess.CompletedProcess(cmd, code, out, "")


class ProfileVersionsTest(unittest.TestCase):
    def test_versions_with_file_names(self):
        root = Path(tempfile.mkdtemp()); (root / "profile").mkdir()
        shutil.copy(ROOT / "examples" / "resume.json", root / "profile")
        self.assertEqual(profile.versions(root)[1], {"key": "automation", "title": "QA Automation Engineer",
                                                     "file": "Alex_Rivera_QA_Automation_Engineer.pdf"})

    def test_no_profile_gives_empty_list(self):
        self.assertEqual(profile.versions(Path(tempfile.mkdtemp())), [])


class AgentsTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.root = Path(tempfile.mkdtemp()) / "my job pipeline"   # a path with spaces
        self.root.mkdir()

    def test_plists_use_absolute_paths_and_schedules(self):
        p = {n: plistlib.loads(agents.plist(n, self.root, "/usr/bin/python3").encode()) for n in agents.NAMES}
        self.assertEqual(p["server"]["ProgramArguments"], ["/usr/bin/python3", "-m", "jobpipe.cli", "serve"])
        self.assertTrue(p["server"]["KeepAlive"])
        self.assertEqual(p["sweep"]["StartCalendarInterval"], {"Hour": 7, "Minute": 0})
        self.assertEqual(p["notifier"]["StartInterval"], 900)
        self.assertEqual(p["sweep"]["WorkingDirectory"], str(self.root))
        self.assertTrue(p["sweep"]["StandardOutPath"].startswith(str(self.root / "logs")))

    def test_install_twice_is_safe_and_uninstall_disables(self):
        run = Recorder()
        for _ in range(2):
            agents.install(self.root, "/usr/bin/python3", run=run, home=self.home, uid=501)
        self.assertEqual(len(list((self.home / "Library" / "LaunchAgents").glob("*.plist"))), 3)
        self.assertEqual(sum(1 for c in run.calls if c[1] == "bootstrap"), 6)
        agents.uninstall(run=run, home=self.home, uid=501)
        self.assertEqual(list((self.home / "Library" / "LaunchAgents").glob("*.plist")), [])
        self.assertEqual(sum(1 for c in run.calls if c[1] == "disable"), 3)


class SweepSetupTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "profile").mkdir()
        for f in ("facts.json", "resume.json"):
            shutil.copy(ROOT / "examples" / f, self.root / "profile")
        self.status = json.dumps({"loggedIn": True, "email": "me@example.com", "configDirectory": "/Users/k/.claude"})

    def test_first_sweep_asks_before_saving_the_account(self):
        run = Recorder({"/x/claude auth": (self.status, 0)})
        ok = cli.confirm_account(self.root, "/x/claude", ask=lambda q: "y", run=run)
        self.assertTrue(ok)
        s = settings.load(self.root)
        self.assertEqual((s["expected_email"], s["config_dir"], s["claude_path"]), ("me@example.com", "/Users/k/.claude", "/x/claude"))

    def test_saying_no_saves_nothing(self):
        run = Recorder({"/x/claude auth": (self.status, 0)})
        self.assertFalse(cli.confirm_account(self.root, "/x/claude", ask=lambda q: "n", run=run))
        self.assertIsNone(settings.load(self.root)["expected_email"])

    def test_sweep_without_profile_explains(self):
        empty = Path(tempfile.mkdtemp())
        self.assertEqual(cli.main(["sweep"], root=empty), 6)

    def test_board_without_profile_still_explains(self):
        self.assertEqual(cli.main(["status"], root=Path(tempfile.mkdtemp())), 0)


class AutoOnTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "profile").mkdir()
        for f in ("facts.json", "resume.json"):
            shutil.copy(ROOT / "examples" / f, self.root / "profile")
        settings.save(self.root, {"expected_email": "me@example.com", "config_dir": "/Users/k/.claude", "claude_path": "/x/claude"})

    def test_without_token_prints_steps_and_installs_nothing(self):
        run = Recorder({"security find-generic-password": ("", 44)})
        installed = []
        code = cli.auto_on(self.root, run=run, install=lambda *a, **k: installed.append(1), token_works=lambda *a: True)
        self.assertEqual(code, 1)
        self.assertEqual(installed, [])

    def test_with_working_token_installs(self):
        run = Recorder({"security find-generic-password": ("sk-ant-" + "x" * 100, 0)})
        installed = []
        code = cli.auto_on(self.root, run=run, install=lambda *a, **k: installed.append(1), token_works=lambda *a: True)
        self.assertEqual((code, installed), (0, [1]))

    def test_broken_token_installs_nothing(self):
        run = Recorder({"security find-generic-password": ("oops", 0)})
        installed = []
        code = cli.auto_on(self.root, run=run, install=lambda *a, **k: installed.append(1), token_works=lambda *a: False)
        self.assertEqual((code, installed), (1, []))


if __name__ == "__main__":
    unittest.main()


class HelpTest(unittest.TestCase):
    def test_internal_commands_hidden(self):
        out = subprocess.run([sys.executable, "-m", "jobpipe.cli", "--help"], capture_output=True, text=True, cwd=ROOT).stdout
        self.assertNotIn("SUPPRESS", out)
        self.assertNotIn("serve", out)
        self.assertIn("sweep", out)

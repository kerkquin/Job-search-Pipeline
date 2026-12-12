import json, tempfile, unittest
from pathlib import Path

from jobpipe import settings


class SettingsTest(unittest.TestCase):
    def test_defaults_without_profile(self):
        s = settings.load(Path(tempfile.mkdtemp()))
        self.assertEqual(s["port"], 8765)
        self.assertEqual(s["max_leads"], 8)
        self.assertIsNone(s["expected_email"])
        self.assertTrue(s["db_path"].endswith("data/board.sqlite"))

    def test_profile_config_overrides(self):
        root = Path(tempfile.mkdtemp())
        (root / "profile").mkdir()
        (root / "profile" / "config.json").write_text(json.dumps({"port": 9001, "interest": "fintech"}))
        s = settings.load(root)
        self.assertEqual((s["port"], s["interest"]), (9001, "fintech"))

    def test_save_merges(self):
        root = Path(tempfile.mkdtemp())
        settings.save(root, {"expected_email": "a@example.com"})
        settings.save(root, {"port": 9002})
        s = settings.load(root)
        self.assertEqual((s["expected_email"], s["port"]), ("a@example.com", 9002))

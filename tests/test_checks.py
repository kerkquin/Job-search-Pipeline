import unittest

from jobpipe import checks

ALL = {"node": "/x/node", "soffice": "/x/soffice", "pdfinfo": "/x/pdfinfo", "pdftotext": "/x/pdftotext", "claude": "/x/claude"}


def run(**kw):
    args = dict(which=ALL.get, disk_free_gb=lambda: 200, claude_logged_in=lambda: True, docx_installed=lambda: True, python=(3, 12), app_exists=lambda p: False)
    args.update(kw)
    return {c.name: c for c in checks.run(**args)}


class ChecksTest(unittest.TestCase):
    def test_all_present_passes(self):
        self.assertTrue(all(c.ok for c in run().values()))

    def test_missing_libreoffice_gives_brew_line(self):
        c = run(which=lambda n: None if n == "soffice" else ALL.get(n))["LibreOffice"]
        self.assertFalse(c.ok)
        self.assertIn("brew install --cask libreoffice", c.fix)

    def test_signed_out_claude(self):
        c = run(claude_logged_in=lambda: False)["Claude sign-in"]
        self.assertFalse(c.ok)
        self.assertIn("claude", c.fix)

    def test_low_disk_fails(self):
        self.assertFalse(run(disk_free_gb=lambda: 5)["Disk space"].ok)

    def test_old_python_fails(self):
        self.assertFalse(run(python=(3, 9))["Python 3.11+"].ok)


if __name__ == "__main__":
    unittest.main()

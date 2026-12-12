import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from privacy_scan import scan  # noqa: E402


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def write(self, name, data, mode="w"):
        p = os.path.join(self.d, name)
        with open(p, mode) as f:
            f.write(data)
        return p

    def test_finds_term_case_insensitively_with_line(self):
        p = self.write("a.md", "hello\nworked at ACME corp\n")
        self.assertEqual(scan([p], ["Acme"]), [(p, 2, "Acme")])

    def test_ignores_binary_files(self):
        p = self.write("b.bin", b"\x00\x01acme", mode="wb")
        self.assertEqual(scan([p], ["acme"]), [])

    def test_empty_terms_find_nothing(self):
        p = self.write("c.md", "acme")
        self.assertEqual(scan([p], []), [])


if __name__ == "__main__":
    unittest.main()


class CommitScanTest(unittest.TestCase):
    def test_finds_term_in_commit_author_email(self):
        from privacy_scan import scan_commits
        log = "abc123\x1fKerk\x1fkerk@acme.com.au\x1fsubject\x1e"  # pii-ok (fake test data)
        self.assertEqual(scan_commits(log, ["acme"]), ["abc123"])

    def test_clean_commits_pass(self):
        from privacy_scan import scan_commits
        self.assertEqual(scan_commits("abc\x1fA\x1fa@users.noreply.github.com\x1fmsg\x1e", ["acme"]), [])

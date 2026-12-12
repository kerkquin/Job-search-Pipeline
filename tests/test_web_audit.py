import json, os, re, subprocess, unittest

WEB = os.path.join(os.path.dirname(__file__), "..", "web", "index.html")


def src():
    return open(WEB).read()


def fn(name):
    m = re.search(r"function " + name + r"\(.*?\)\{.*?\n\}", src(), re.S)
    assert m, name + " missing"
    return m.group(0)


class AuditFixTest(unittest.TestCase):
    def test_1_interview_dialog_opens_after_save_finishes(self):
        self.assertRegex(src(), r"await save\(r\.id,\{\.\.\.clean\(r\),status:n")
        self.assertRegex(src(), r"document\.addEventListener\('click',async e=>")

    def test_2_hours_is_free_text_so_finder_values_survive_edit(self):
        self.assertRegex(src(), r'<input id="f_hours" list="hoursList"')
        self.assertNotIn('<select id="f_hours"', src())

    def test_3_open_dialog_resets_delete_confirmation(self):
        body = fn("openDlg")
        self.assertIn("dataset.c=''", body)
        self.assertIn("textContent='Delete'", body)

    def test_4_card_text_wraps_and_notes_keep_line_breaks(self):
        self.assertRegex(src(), r"\.c \.m\{[^}]*overflow-wrap:anywhere")
        self.assertRegex(src(), r"\.c \.m\.notes\{[^}]*white-space:pre-wrap")

    def test_5_closed_statuses_never_overdue(self):
        js = ("const CLOSED=['rejected','noreply','dismissed'];const today=()=>'2026-12-12';"
              + fn("overdue")
              + "\nconsole.log(JSON.stringify([{status:'noreply',next:'2026-12-01'},{status:'offer',next:'2026-12-01'},"
                "{status:'submitted',next:'2026-12-01'},{status:'lead',next:'2026-12-01'},{status:'skipped',next:'2026-12-01'}].map(r=>!!overdue(r))))")
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, [False, False, True, False, False])

    def test_6_no_empty_board_before_data_loads(self):
        self.assertNotRegex(src(), r"\nrender\(\);load\(\);")
        self.assertIn("body:not(.ready) .needs-data{display:none}", src())
        self.assertIn("document.body.classList.add('ready')", src())
        self.assertGreaterEqual(src().count('needs-data'), 4)

    def test_7_wide_screens_show_all_columns(self):
        self.assertNotIn("@media(min-width:1100px){.board", src())
        self.assertRegex(src(), r"\.board\{display:grid;grid-auto-flow:column;grid-auto-columns:minmax\(260px,1fr\)[^}]*overflow-x:auto")
        self.assertIn(".board::-webkit-scrollbar{height:12px}", src())
        self.assertIn('class="wrap wide"', src())
        self.assertRegex(src(), r"\.wrap\.wide\{max-width:1680px\}")

    def test_8_no_external_font(self):
        self.assertNotIn("fonts.googleapis", src())

    def test_9_csv_has_utf8_bom(self):
        self.assertIn("new Blob(['\\ufeff'+csv]", src())


if __name__ == "__main__":
    unittest.main()

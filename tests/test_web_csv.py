import json, os, re, subprocess, unittest

WEB = os.path.join(os.path.dirname(__file__), "..", "web", "index.html")


class CsvCellTest(unittest.TestCase):
    def test_formula_cells_are_neutralised(self):
        src = open(WEB).read()
        m = re.search(r"function csvCell\(v\)\{.*?\n\}", src, re.S)
        self.assertIsNotNone(m, "csvCell function missing")
        cases = ['=HYPERLINK("x")', "+1", "-2", "@a", "\tx", "Acme", 'say "hi"']
        js = m.group(0) + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(csvCell)));"
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, ['"\'=HYPERLINK(""x"")"', '"\'+1"', '"\'-2"', '"\'@a"', '"\'\tx"', '"Acme"', '"say ""hi"""'])


if __name__ == "__main__":
    unittest.main()


class ResumeForTest(unittest.TestCase):
    PROFILE = [{"key": "general", "title": "Senior QA Engineer", "file": "Alex_Rivera_Senior_QA_Engineer.pdf"},
               {"key": "automation", "title": "QA Automation Engineer", "file": "Alex_Rivera_QA_Automation_Engineer.pdf"}]

    def run_fn(self, rows):
        src = open(WEB).read()
        m = re.search(r"function resumeFor\(r\)\{.*?\n\}", src, re.S)
        self.assertIsNotNone(m, "resumeFor function missing")
        js = "let PROFILE=" + json.dumps(self.PROFILE) + ";" + m.group(0) + "\nconsole.log(JSON.stringify(" + json.dumps(rows) + ".map(resumeFor)));"
        return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)

    def test_uses_the_users_own_versions(self):
        out = self.run_fn([{"prep": {"resume": "automation"}}, {"version": "general"}, {"prep": {"resume": "gone"}}, {}])
        self.assertEqual(out[0], {"key": "automation", "label": "QA Automation Engineer", "file": "Alex_Rivera_QA_Automation_Engineer.pdf"})
        self.assertEqual(out[1]["key"], "general")
        self.assertIsNone(out[2])
        self.assertIsNone(out[3])

    def test_page_has_no_personal_names_and_loads_profile(self):
        src = open(WEB).read()
        self.assertNotIn("Quinamot", src)
        self.assertNotIn("'kerk'", src)
        self.assertNotIn('value="master"', src)
        self.assertIn("fetch('/api/profile'", src)
        self.assertIn("Use resume:", src)
        self.assertIn("version:resumeFor(r)?.key", src)

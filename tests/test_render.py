import copy, json, os, shutil, subprocess, tempfile, unittest

from jobpipe import render

ROOT = os.path.join(os.path.dirname(__file__), "..")
EX = os.path.join(ROOT, "examples")
HAVE = shutil.which("node") and os.path.isdir(os.path.join(ROOT, "node_modules", "docx")) \
    and shutil.which("soffice") and shutil.which("pdftotext") and shutil.which("pdfinfo")


@unittest.skipUnless(HAVE, "needs node, npm install, LibreOffice and poppler")
class RenderTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.resume = json.load(open(os.path.join(EX, "resume.json")))

    def write(self, data):
        p = os.path.join(self.d, "resume.json")
        json.dump(data, open(p, "w"), ensure_ascii=False)
        return p

    def text(self, pdf):
        return subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout

    def test_both_versions_render_and_pass_checks(self):
        p = self.write(self.resume)
        for v in self.resume["versions"]:
            pdf = render.build(p, self.d, v["key"])
            self.assertTrue(pdf.exists() and pdf.with_suffix(".docx").exists())
            self.assertTrue(pdf.name.startswith("Alex_Rivera_"))
            self.assertEqual(render.check_pdf(pdf, 1, self.resume, v), [])

    def test_accents_survive(self):
        r = copy.deepcopy(self.resume)
        r["contact"]["name"] = "José Peña"
        pdf = render.build(self.write(r), self.d, "general")
        self.assertIn("José Peña", self.text(pdf))

    def test_empty_sections_are_skipped(self):
        pdf = render.build(self.write(self.resume), self.d, "general")
        self.assertNotIn("PROJECTS", self.text(pdf))
        self.assertIn("CERTIFICATIONS", self.text(pdf))

    def test_too_many_pages_reported(self):
        pdf = render.build(self.write(self.resume), self.d, "general")
        self.assertEqual(render.check_pdf(pdf, 0, self.resume, self.resume["versions"][0])[0][:5], "Pages")


if __name__ == "__main__":
    unittest.main()

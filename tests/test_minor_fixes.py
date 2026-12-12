import copy, json, os, sys, tempfile, unittest
from pathlib import Path

from jobpipe import render, schema

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from privacy_scan import pii  # noqa: E402

FACTS = json.load(open(ROOT / "examples" / "facts.json"))
RESUME = json.load(open(ROOT / "examples" / "resume.json"))


class SameTitleVersions(unittest.TestCase):
    def test_versions_with_same_title_get_different_files(self):
        r = copy.deepcopy(RESUME)
        r["versions"][1]["title"] = r["versions"][0]["title"]
        a, b = (render.file_stem(r, v) for v in r["versions"])
        self.assertNotEqual(a, b)
        self.assertEqual(render.file_stem(RESUME, RESUME["versions"][0]), "Alex_Rivera_Senior_QA_Engineer")


class CompanySuffixes(unittest.TestCase):
    def test_legal_suffix_and_punctuation_still_match(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["company"] = "Northwind Labs, Inc."
        r["versions"][0]["roles"][1]["company"] = "BRIGHTLINE RETAIL LLC"
        self.assertEqual(schema.validate_resume(r, FACTS)[0], [])

    def test_different_company_still_fails(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["company"] = "Northwind Software"
        self.assertTrue(schema.validate_resume(r, FACTS)[0])


class CommonNumberPhrases(unittest.TestCase):
    def test_24_7_is_not_a_claim(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["bullets"].append("Supported a 24/7 store and a 24x7 help desk.")
        self.assertEqual(schema.validate_resume(r, FACTS)[0], [])


class GenericPersonalDataScan(unittest.TestCase):
    def test_flags_real_looking_email_and_phone(self):
        self.assertTrue(pii("contact me at jane.doe@gmail.com"))  # pii-ok (fake test data)
        self.assertTrue(pii("call +63 917 123 4567"))  # pii-ok (fake test data)
        self.assertTrue(pii("call (415) 867-5309"))  # pii-ok (fake test data)

    def test_allows_example_and_noreply_and_555(self):
        self.assertEqual(pii("alex.rivera@example.com, 1+x@users.noreply.github.com, noreply@anthropic.com"), [])
        self.assertEqual(pii("+1 555 010 2030"), [])
        self.assertEqual(pii("version 1.2.3, 2019-03, 10.5 pt, 12240 x 15840"), [])


if __name__ == "__main__":
    unittest.main()

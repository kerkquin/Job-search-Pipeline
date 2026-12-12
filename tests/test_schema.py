import copy, json, os, unittest
from datetime import date

from jobpipe.schema import page_limit, validate_facts, validate_resume

EX = os.path.join(os.path.dirname(__file__), "..", "examples")
FACTS = json.load(open(os.path.join(EX, "facts.json")))
RESUME = json.load(open(os.path.join(EX, "resume.json")))


class SchemaTest(unittest.TestCase):
    def test_examples_are_clean(self):
        self.assertEqual(validate_facts(FACTS), [])
        self.assertEqual(validate_resume(RESUME, FACTS), ([], []))

    def test_facts_need_name_email_and_roles(self):
        errs = validate_facts({"contact": {}, "roles": [{"company": "X"}]})
        self.assertTrue(any("name" in e for e in errs))
        self.assertTrue(any("email" in e for e in errs))
        self.assertTrue(any("title" in e for e in errs))

    def test_invented_number_is_an_error(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["bullets"].append("Cut bugs by 40%.")
        errs, _ = validate_resume(r, FACTS)
        self.assertTrue(any("40" in e for e in errs))

    def test_never_mention_caught_in_any_case(self):
        r = copy.deepcopy(RESUME)
        r["versions"][1]["summary"] += " Also freelanced for CONTOSO FREELANCE."
        errs, _ = validate_resume(r, FACTS)
        self.assertTrue(any("never-mention" in e for e in errs))

    def test_unknown_company_is_an_error(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["company"] = "Globex"
        errs, _ = validate_resume(r, FACTS)
        self.assertTrue(any("Globex" in e for e in errs))

    def test_buzzwords_warn(self):
        r = copy.deepcopy(RESUME)
        r["versions"][0]["roles"][0]["bullets"][0] = "Spearheaded checkout testing."
        errs, warns = validate_resume(r, FACTS)
        self.assertEqual(errs, [])
        self.assertTrue(any("spearheaded" in w for w in warns))

    def test_page_limit(self):
        f = copy.deepcopy(FACTS)
        today = date(2026, 12, 12)
        self.assertEqual(page_limit(f, today), 2)  # earliest 2015
        f["roles"] = [r for r in f["roles"] if r["start"].startswith("2019")]
        self.assertEqual(page_limit(f, today), 1)


if __name__ == "__main__":
    unittest.main()

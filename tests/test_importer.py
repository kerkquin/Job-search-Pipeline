import copy, os, tempfile, unittest
from jobpipe.store import connect, put_app, get_app, list_apps
from jobpipe.importer import CRITERIA, band_for, validate_lead, import_leads, lead_to_app

TODAY = "2026-12-12"
NEVER = ["Contoso Freelance"]
VERSIONS = ["general", "automation"]


def good_lead(score=11, n=0, **over):
    # criteria summing to `score` (max 14)
    keys = CRITERIA
    crit, left = {}, score
    for k in keys:
        crit[k] = min(2, left)
        left -= crit[k]
    lead = {
        "company": f"Acme {n}", "role": "Senior QA Engineer",
        "link": f"https://jobs.acme.com/{n}", "setup": "Fully remote",
        "hours": "US Central business hours", "salary": "", "checked": TODAY,
        "evidence": "Fully remote role open to candidates in the United States. Apply now.",
        "criteria": crit, "score": score, "reasons": "fits",
        "prep": {"resume": "automation", "why": "w", "gaps": "g", "note": "n", "answers": "a"},
    }
    lead.update(over)
    return lead


class ImporterTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.conn = connect(os.path.join(self.dir.name, "b.sqlite"))

    def tearDown(self):
        self.conn.close()
        self.dir.cleanup()

    def test_band_edges(self):
        self.assertEqual([band_for(s) for s in (14, 10, 9, 7, 6, 0)],
                         ["ready", "ready", "stretch", "stretch", "skipped", "skipped"])

    def test_rejects_non_https_link(self):
        self.assertIn("https", validate_lead(good_lead(link="http://x.com/j"), TODAY, []))

    def test_rejects_missing_evidence(self):
        self.assertIn("evidence", validate_lead(good_lead(evidence="  "), TODAY, []))

    def test_rejects_stale_checked(self):
        self.assertIn("checked", validate_lead(good_lead(checked="2026-12-11"), TODAY, []))

    def test_rejects_score_mismatch(self):
        self.assertIn("score", validate_lead(good_lead(11) | {"score": 12}, TODAY, []))

    def test_rejects_criterion_out_of_range(self):
        bad = good_lead()
        bad["criteria"]["interest_fit"] = 3
        self.assertIsNotNone(validate_lead(bad, TODAY, []))
        missing = good_lead()
        del missing["criteria"]["pay"]
        self.assertIsNotNone(validate_lead(missing, TODAY, []))

    def test_rejects_never_mention_anywhere(self):
        lead = good_lead()
        lead["prep"]["note"] = "freelanced for CONTOSO FREELANCE"
        self.assertIn("never-mention", validate_lead(lead, TODAY, [], never=NEVER, versions=VERSIONS))

    def test_never_mention_uses_word_boundaries(self):
        lead = good_lead()
        lead["prep"]["note"] = "maintained tests"
        self.assertIsNone(validate_lead(lead, TODAY, [], never=["AI"], versions=VERSIONS))

    def test_resume_must_be_one_of_the_users_versions(self):
        self.assertIn("prep.resume", validate_lead(good_lead(), TODAY, [], versions=["general"]))
        self.assertIsNone(validate_lead(good_lead(), TODAY, [], versions=VERSIONS))

    def test_duplicate_link_ignores_trailing_slash_and_utm(self):
        stored = [{"id": "x", "company": "Other", "role": "Other", "link": "https://Jobs.example.com/a/"}]
        lead = good_lead(link="https://jobs.example.com/a?utm_source=x")
        self.assertIn("duplicate", validate_lead(lead, TODAY, stored))

    def test_rejects_duplicate_company_role_case_insensitive(self):
        stored = [{"id": "x", "company": "acme 0 ", "role": "SENIOR QA ENGINEER", "link": "https://z.com/1"}]
        self.assertIn("duplicate", validate_lead(good_lead(), TODAY, stored))

    def test_band_recomputed_overrides_claude(self):
        res = import_leads(self.conn, [good_lead(8, band="ready")], TODAY, 8)
        self.assertEqual(get_app(self.conn, res["inserted"][0])["band"], "stretch")

    def test_cap_max_leads(self):
        leads = [good_lead(11, n=i) for i in range(10)] + [good_lead(5, n=99)]
        res = import_leads(self.conn, leads, TODAY, 8)
        self.assertEqual(len(res["inserted"]), 9)  # 8 ready + 1 skipped (not capped)
        self.assertEqual([r[1] for r in res["rejected"]], ["daily cap", "daily cap"])
        skipped = [a for a in list_apps(self.conn) if a["status"] == "skipped"]
        self.assertEqual(len(skipped), 1)

    def test_import_never_overwrites_existing_id(self):
        lead = good_lead(link="https://new.example.com/q")
        id_, _ = lead_to_app(lead)
        put_app(self.conn, id_, {"company": "X", "role": "Y", "status": "submitted", "link": "https://old.example.com"})
        res = import_leads(self.conn, [lead], TODAY, 8)
        self.assertEqual(res["inserted"], [])
        self.assertEqual(get_app(self.conn, id_)["status"], "submitted")


if __name__ == "__main__":
    unittest.main()


class LinkAndRaceTest(ImporterTest):
    def test_norm_link_variants_are_duplicates(self):
        from jobpipe.importer import norm_link
        pairs = [
            ("https://www.linkedin.com/jobs/view/123", "https://linkedin.com/jobs/view/123"),
            ("https://boards.greenhouse.io/x/jobs/1?gh_src=abc", "https://boards.greenhouse.io/x/jobs/1"),
            ("https://www.linkedin.com/jobs/view/123?refId=a&trackingId=b", "https://linkedin.com/jobs/view/123"),
            ("https://jobs.lever.co/acme/uuid/apply", "https://jobs.lever.co/acme/uuid"),
            ("https://x.com/j?b=2&a=1", "https://x.com/j?a=1&b=2"),
            ("https://x.com:443/j", "https://x.com/j"),
        ]
        for a, b in pairs:
            self.assertEqual(norm_link(a), norm_link(b), (a, b))

    def test_norm_link_keeps_job_id_params(self):
        from jobpipe.importer import norm_link
        self.assertNotEqual(norm_link("https://x.com/job?id=1"), norm_link("https://x.com/job?id=2"))

    def test_insert_does_not_overwrite_when_check_races(self):
        import jobpipe.importer as imp
        lead = good_lead(link="https://new.example.com/q")
        id_, _ = lead_to_app(lead)
        put_app(self.conn, id_, {"company": "X", "role": "Y", "status": "submitted", "link": "https://old.example.com"})
        real = imp.get_app
        imp.get_app = lambda conn, i: None  # pretend the check ran before another writer
        try:
            res = import_leads(self.conn, [lead], TODAY, 8)
        finally:
            imp.get_app = real
        self.assertEqual(res["inserted"], [])
        self.assertEqual(get_app(self.conn, id_)["status"], "submitted")

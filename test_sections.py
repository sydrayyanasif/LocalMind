import unittest
import app
import studio


class SectionTests(unittest.TestCase):
    def test_overlap_stops_at_each_job_and_project(self):
        text = ("PROFESSIONAL EXPERIENCE\nEngineer, North May 2024 – Present\n"
                + "Testing software. " * 75
                + "\n• Evaluated the assistant.\nAnalyst, South Jan 2023 - Apr 2024\n"
                "• Prepared training data.\nPROJECTS\nDashboard May 2023 – June 2023\n"
                "• Measured latency.\nEDUCATION\nMaster of Science 2020 – 2022")
        parts = list(app.passages(text))
        self.assertTrue(all(len(p) <= 850 for p in parts))
        job = next(p for p in parts if "South" in p)
        self.assertIn("training data", job)
        self.assertNotIn("assistant", job)
        self.assertNotIn("Dashboard", job)
        self.assertFalse(any("latency" in p and "Master" in p for p in parts))

    def test_provider_citations_link_only_to_retrieved_ids(self):
        result = studio.finalize(dict(answer="One【1†L1-L2】 two【2】 both [1, 2] bad [9]", hits=[1,2]))
        self.assertEqual(result["answer"], "One[1] two[2] both [1] [2] bad (invalid citation)")
        self.assertIn("citation_note", result)

    def test_no_invented_citation(self):
        result = studio.finalize(dict(answer="No support.", hits=[1]))
        self.assertEqual(result["answer"], "No support.")
        self.assertIn("citation_note", result)

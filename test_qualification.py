import unittest
import qualification


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            ("rules.pptx / slide 1", "Qualification requires at least 90% of target and a response time of at most 6 hours.", {}),
            ("one.pdf / page 1", "Alpha's response time is 5 hours.", {}),
            ("two.docx / body", "Beta's response time is 9 hours.", {}),
            ("data.xlsx / Deliveries row 2", "Supplier: Alpha | Target: 200 | Actual: 190", {}),
            ("data.xlsx / Deliveries row 3", "Supplier: Beta | Target: 50 | Actual: 60", {}),
        ]

    def test_calculation_and_followup(self):
        result = qualification.answer("Which supplier qualifies?", self.rows, {})
        self.assertIn("Alpha qualifies", result["answer"])
        self.assertIn("Beta does not qualify", result["answer"])
        self.assertEqual(len(result["hits"]), 5)
        result = qualification.answer("Why didn't Beta qualify?", self.rows, result)
        self.assertIn("9 hours", result["answer"])
        self.assertEqual(len(result["hits"]), 3)
        result = qualification.answer("Would both qualify if the response time limit were 10 hours?", self.rows, result)
        self.assertIn("hypothetical", result["answer"])
        self.assertIn("Beta qualifies", result["answer"])

    def test_refuses_ambiguous_evidence(self):
        rows = self.rows + [("data.xlsx / Deliveries row 4", "Supplier: Gamma | Target: 20", {})]
        self.assertIn("ambiguous", qualification.answer("Who qualifies?", rows, {})["answer"])
        rows = list(self.rows)
        rows[0] = (rows[0][0], rows[0][1][:-1] + " and a safety certificate.", {})
        self.assertIsNone(qualification.answer("Who qualifies?", rows, {}))

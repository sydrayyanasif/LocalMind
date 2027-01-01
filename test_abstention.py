import unittest
from evaluate_abstention import CALIBRATION, EVALUATION, evaluate, calibrate


class AbstentionTests(unittest.TestCase):
    def test_calibration_and_test_disjoint(self):
        texts = lambda cases: {t for rows, pos, _, neg in cases for t in rows + [pos, neg]}
        self.assertFalse(texts(CALIBRATION) & texts(EVALUATION))
        self.assertIn(calibrate(), (0, .25, .5, .75, 1))

    def test_both_conflicting_sources_needed(self):
        cases = [(["Booking fee is five", "Parking fee is eight"],
                  "Booking charge", {0, 1}, "Laptop")]
        result = evaluate(cases, 0)
        self.assertEqual(result["covered"], 0)
        self.assertEqual(result["abstained"], 1)
        self.assertEqual(result["supported_sources"], 1)

import unittest
from decimal import Decimal as D

from lending.scoring import score


class ScorecardTests(unittest.TestCase):
    def test_table(self):
        # income, debt, months, repaid, late, defaulted -> score, grade, APR, maximum
        for inputs, expected in (
            (("6000", "600", 60, 1, 0, 0), (100, "A", "8.00", "50000.00")),
            (("5000", "1000", 24, 0, 0, 0), (75, "B", "12.00", "30000.00")),
            (("3000", "1050", 12, 0, 0, 0), (55, "C", "18.00", "15000.00")),
            (("1500", "750", 12, 0, 0, 0), (40, "D", "24.00", "7500.00")),
            (("1000", "600", 6, 3, 1, 0), (15, "E", "32.00", "2500.00")),
            (("9000", "0", 90, 2, 0, 1), (80, "E", "32.00", "2500.00")),
            (("200", "0", 60, 0, 0, 0), (75, "B", "12.00", "2000.00")),
            (("9.99", "0", 0, 0, 0, 0), (55, "C", "18.00", "0.00")),
            (("0", "0", 0, 0, 0, 0), (10, "E", "32.00", "0.00")),
        ):
            with self.subTest(inputs=inputs):
                result = score(D(inputs[0]), D(inputs[1]), *inputs[2:])
                self.assertEqual((result.score, result.grade, str(result.apr), str(result.max_amount)), expected)
                self.assertEqual(sum(points for _, points in result.reasons), result.score)

    def test_reason_codes(self):
        self.assertEqual(
            score(D("4000"), D("2400"), 3, 1, 1).reasons,
            (("debt_very_high", 0), ("income_good", 15), ("employment_new", 0), ("history_late", 5)),
        )

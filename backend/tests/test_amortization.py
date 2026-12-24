import random
import unittest
from datetime import date
from decimal import Decimal as D

from lending.amortization import add_months, schedule, split

START = date(2027, 1, 15)


def money(cents):
    return D(cents).scaleb(-2)


class ScheduleTests(unittest.TestCase):
    def check(self, amount, apr, term):
        rows = schedule(amount, apr, term, START)
        self.assertEqual(len(rows), term)
        self.assertEqual(sum(r.principal for r in rows), amount)
        self.assertEqual(rows[-1].balance, 0)
        owed = amount
        for row in rows:
            self.assertEqual(row.interest, (owed * apr / 1200).quantize(D("0.01"), "ROUND_HALF_UP"))
            owed -= row.principal
            self.assertEqual(row.balance, owed)
            self.assertTrue(row.principal > 0 and row.interest >= 0 and row.balance >= 0)
            for value in row[2:]:
                self.assertEqual(value.as_tuple().exponent, -2)
        self.assertEqual(len({r.principal + r.interest for r in rows[:-1]}), 1)
        return rows

    def test_known_schedule(self):
        rows = self.check(D("1000.00"), D("12"), 3)
        self.assertEqual(
            [(str(r.principal), str(r.interest), str(r.balance)) for r in rows],
            [("330.02", "10.00", "669.98"), ("333.32", "6.70", "336.66"), ("336.66", "3.37", "0.00")],
        )

    def test_products_within_limits(self):
        rng = random.Random(1)
        edges = [(10_000, 0, 3), (10_000, 0, 60), (10_000, 3600, 60), (5_000_000, 3600, 60), (5_000_000, 0, 3)]
        cases = [(rng.randint(10_000, 5_000_000), rng.randint(0, 3600), rng.randint(3, 60)) for _ in range(3000)]
        for cents, apr, term in edges + cases:
            with self.subTest(cents=cents, apr=apr, term=term):
                self.check(money(cents), money(apr), term)

    def test_b14_last_instalment_takes_the_cents(self):
        rows = self.check(D("1000.00"), D("0"), 3)
        self.assertEqual([str(r.principal) for r in rows], ["333.33", "333.33", "333.34"])
        self.check(D("1000.00"), D("12"), 6)
        self.check(D("5000.00"), D("15"), 6)

    def test_b15_terms_that_cannot_be_repaid_are_refused(self):
        for amount, apr, term in (
            ("100000", "50", 360),  # the instalment equals the interest
            ("0.01", "0", 12),  # zero instalments
            ("0.10", "0", 12),  # repaid before the term ends
        ):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                schedule(D(amount), D(apr), term, START)

    def test_b16_zero_rate_is_quantised(self):
        rows = schedule(D("1000"), D("0"), 3, START)
        self.assertEqual(str(sum(r.principal + r.interest for r in rows)), "1000.00")

    def test_due_dates(self):
        for start, months, due in (
            (date(2027, 1, 31), 1, date(2027, 2, 28)),
            (date(2027, 1, 31), 2, date(2027, 3, 31)),
            (date(2027, 1, 31), 3, date(2027, 4, 30)),
            (date(2028, 1, 31), 1, date(2028, 2, 29)),
            (date(2028, 2, 29), 12, date(2029, 2, 28)),
            (date(2028, 2, 29), 48, date(2032, 2, 29)),
            (date(2027, 11, 30), 3, date(2028, 2, 29)),
            (date(2027, 12, 15), 1, date(2028, 1, 15)),
        ):
            with self.subTest(start=start, months=months):
                self.assertEqual(add_months(start, months), due)
        rows = schedule(D("300"), D("0"), 3, date(2027, 1, 31))
        self.assertEqual([r.due_date for r in rows], [date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)])


class SplitTests(unittest.TestCase):
    def test_largest_remainder_then_lowest_id(self):
        even = {3: D("50"), 1: D("50"), 2: D("50")}
        self.assertEqual(split(D("100.00"), even), {1: D("33.34"), 2: D("33.33"), 3: D("33.33")})
        self.assertEqual(split(D("0.01"), {1: D("25"), 2: D("75")}), {1: D("0.00"), 2: D("0.01")})

    def test_sums_exactly_and_never_passes_what_is_owed(self):
        rng = random.Random(2)
        for _ in range(3000):
            weights = {i: money(rng.choice([0, 1, rng.randint(1, 5_000_000)])) for i in range(rng.randint(1, 20))}
            weights[99] = money(rng.randint(1, 5_000_000))
            whole = sum(weights.values())
            principal = money(rng.randint(0, int(whole * 100)))
            for amount in (principal, whole, money(rng.randint(0, 100_000))):
                shares = split(amount, weights)
                self.assertEqual(sum(shares.values()), amount)
                self.assertEqual(shares, split(amount, dict(reversed(weights.items()))))
                for key, share in shares.items():
                    self.assertLess(abs(share - amount * weights[key] / whole), D("0.01"))
                    if amount <= whole:
                        self.assertLessEqual(share, weights[key])

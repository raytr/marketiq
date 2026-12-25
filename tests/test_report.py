import unittest

from marketiq.models import Comparison, Observation, Source
from marketiq.report import _comparison_row


class ComparisonTests(unittest.TestCase):
    def row(self, old, new, unit, excerpt, period="FY2"):
        sources = {1: Source(1, "https://example.test", "Results", excerpt, None)}
        pair = Comparison(
            metric="Measure",
            unit=unit,
            previous=Observation(period="FY1", value=old, source_id=1),
            latest=Observation(period=period, value=new, source_id=1),
        )
        return _comparison_row(pair, sources)

    def test_growth_and_absolute_differences(self):
        cases = [
            ("1000", "1240", "USD m", "1,000 and 1,240", "+24.00%"),
            ("100", "70", "USD m", "100 and 70", "-30.00%"),
            ("8.2", "8.1", "%", "8.2% and 8.1%", "-0.10 pp"),
            ("13", "15", "x", "13x and 15x", "+2.00x"),
            ("-10", "2", "USD m", "−10 and 2", "+12.00 USD m"),
            ("0", "10", "USD m", "0 and 10", "+10.00 USD m"),
        ]
        for old, new, unit, excerpt, expected in cases:
            with self.subTest(old=old, unit=unit):
                self.assertIn(expected, self.row(old, new, unit, excerpt))

    def test_missing_partial_or_malformed_numbers_are_suppressed(self):
        for value in ["2", "500", "100", "NaN", "inf", "1000.11", "4"]:
            with self.subTest(value=value):
                self.assertIsNone(self.row("10", value, "USD", "10, 1,500 and 100.2, -4"))

    def test_matching_periods_are_rejected(self):
        self.assertIsNone(self.row("10", "11", "USD", "10 and 11", period="fy1"))

    def test_unsigned_values_cannot_replace_losses_or_partial_numbers(self):
        for token in [
            "-$10",
            "− 10",
            "($10)",
            "(USD 10)",
            "-US$10",
            "-USD 10",
            "1e10",
            "FY10",
            "1e-10",
            "10,7",
            "10.75",
        ]:
            with self.subTest(token=token):
                self.assertIsNone(self.row("10", "2", "USD", f"{token} then 2"))
        for token in ["-$10", "− 10", "$-10", "- $ 10"]:
            with self.subTest(token=token):
                self.assertIn("+12.00 USD", self.row("-10", "2", "USD", f"{token} then 2"))

    def test_common_units_are_normalized(self):
        for unit, expected in [("percent", "-8.00 pp"), ("X", "-8.00x"), ("times", "-8.00x")]:
            with self.subTest(unit=unit):
                self.assertIn(expected, self.row("10", "2", unit, "10 then 2"))

    def test_dates_and_grouped_values_are_not_standalone_numbers(self):
        for token in ["10/12/2022", "12/10/2022", "2022/12/10", "1 010", "1\u202f010", "10 000"]:
            with self.subTest(token=token):
                self.assertIsNone(self.row("10", "2", "USD", f"{token} then 2"))

    def test_compact_amounts_must_match_the_reported_scale(self):
        evidence = "FY1: $10.26B and FY2: $20.52bn"
        self.assertIn("+100.00%", self.row("10.26", "20.52", "USD billion", evidence))
        self.assertIsNone(self.row("10.26", "20.52", "USD million", evidence))
        self.assertIsNone(self.row("10.26", "20.52", "USD", evidence))

    def test_excluded_spans_cannot_create_new_amounts(self):
        self.assertIsNone(self.row("1", "20", "USD", "EPS 1,010/2,020"))
        self.assertIsNone(self.row("10", "2", "USD", "EPS 10.26 / 20.52, next 2"))
        self.assertIsNone(self.row("10", "2", "USD", "As of 10:30, next 2"))

    def test_period_labels_preserve_valid_observations(self):
        self.assertIn("+2.50 pp", self.row("10", "12.5", "%", "FY1: 10% and FY2: 12.5%"))

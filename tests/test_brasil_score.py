"""Tests use a SYNTHETIC points table: it checks the code, not the published score."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import brasil_score as bs  # noqa: E402


def synthetic_table():
    one = lambda cut: {"ranges": [{"min": None, "max": cut, "points": 0},
                                  {"min": cut + 0.001, "max": None, "points": 1}]}
    return {"variables": {
        "age": one(64), "sex": {"female": 0, "male": 1},
        "respiratory_rate": one(22), "heart_rate": one(100),
        "oxygen_saturation": {"ranges": [{"min": None, "max": 93, "points": 2},
                                         {"min": 93.001, "max": None, "points": 0}]},
        "systolic_bp": {"ranges": [{"min": None, "max": 90, "points": 2},
                                   {"min": 90.001, "max": None, "points": 0}]},
        "temperature": one(38)}}


class TestBands(unittest.TestCase):
    def test_published_bands(self):
        self.assertEqual(bs.risk_band(0), "low")
        self.assertEqual(bs.risk_band(3), "low")
        self.assertEqual(bs.risk_band(3.3), "moderate")
        self.assertEqual(bs.risk_band(4), "moderate")
        self.assertEqual(bs.risk_band(7), "moderate")
        self.assertEqual(bs.risk_band(8), "high")


class TestScoring(unittest.TestCase):
    def test_breakdown_sums(self):
        p = {"age": 70, "sex": "M", "respiratory_rate": 26, "heart_rate": 110,
             "oxygen_saturation": 90, "systolic_bp": 85, "temperature": 36.5}
        total, band, parts = bs.score_patient(p, synthetic_table())
        self.assertEqual(total, sum(parts.values()))
        self.assertEqual(total, 8)
        self.assertEqual(band, "high")

    def test_missing_value(self):
        with self.assertRaises(ValueError):
            bs.score_patient({"age": 50}, synthetic_table())

    def test_incomplete_table_refused(self):
        table = synthetic_table()
        table["variables"]["sex"]["male"] = None
        with self.assertRaises(bs.TableError):
            bs.validate_table(table)


class TestPublishedTable(unittest.TestCase):
    """Checks against the published table (Table 3 of the article)."""

    def setUp(self):
        here = os.path.dirname(__file__)
        self.table = bs.load_table(os.path.join(here, "..", "points_table.json"))

    def test_maximum_is_8_3(self):
        worst = {"age": 80, "sex": "male", "respiratory_rate": 30, "heart_rate": 140,
                 "oxygen_saturation": 90, "systolic_bp": 90, "temperature": 38.5}
        total, band, _ = bs.score_patient(worst, self.table)
        self.assertEqual(total, 8.3)
        self.assertEqual(band, "high")

    def test_healthy_adult_scores_zero(self):
        p = {"age": 40, "sex": "female", "respiratory_rate": 16, "heart_rate": 75,
             "oxygen_saturation": 99, "systolic_bp": 125, "temperature": 36.5}
        self.assertEqual(bs.score_patient(p, self.table)[0], 0)

    def test_fractional_points(self):
        p = {"age": 70, "sex": "M", "respiratory_rate": 24, "heart_rate": 95,
             "oxygen_saturation": 99, "systolic_bp": 120, "temperature": 34.5}
        total, band, _ = bs.score_patient(p, self.table)
        self.assertEqual(total, 3.5)
        self.assertEqual(band, "moderate")

    def test_out_of_range_flagged(self):
        p = {"age": 40, "sex": "F", "respiratory_rate": 16, "heart_rate": 170,
             "oxygen_saturation": 99, "systolic_bp": 125, "temperature": 36.5}
        with self.assertRaises(ValueError):
            bs.score_patient(p, self.table)


class TestAudit(unittest.TestCase):
    def test_auc_perfect_and_ties(self):
        self.assertEqual(bs.auc([1, 2, 3, 4], [0, 0, 1, 1]), 1.0)
        self.assertEqual(bs.auc([1, 1], [0, 1]), 0.5)
        self.assertIsNone(bs.auc([1, 2], [0, 0]))

    def test_subgroups(self):
        rows = [{"score": s, "outcome": y, "sex": x} for s, y, x in
                [(1, 0, "F"), (9, 1, "F"), (2, 0, "M"), (8, 1, "M"), (5, 0, "M")]]
        report = bs.audit(rows, ["sex"])
        self.assertEqual(report[0]["n"], 5)
        self.assertEqual({r["value"] for r in report[1:]}, {"F", "M"})


if __name__ == "__main__":
    unittest.main()

"""Tests for the statistics and the decision rule."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "stats"))

import engine      # noqa: E402


class ZTestTests(unittest.TestCase):
    def test_known_result(self):
        # 4.2% vs 4.6% on 100k users each: a real, modest lift.
        control = {"users": 100000, "conversions": 4200}
        treatment = {"users": 100000, "conversions": 4600}
        result = engine.z_test(control, treatment)
        self.assertAlmostEqual(result["control_rate"], 0.042, places=6)
        self.assertAlmostEqual(result["treatment_rate"], 0.046, places=6)
        self.assertLess(result["p"], 0.001)
        self.assertGreater(result["z"], 3)

    def test_identical_arms_are_not_significant(self):
        arm = {"users": 50000, "conversions": 2500}
        self.assertGreater(engine.z_test(arm, arm)["p"], 0.99)

    def test_lift_interval_contains_the_estimate(self):
        control = {"users": 40000, "conversions": 1600}
        treatment = {"users": 40000, "conversions": 1720}
        lift = engine.relative_lift(control, treatment)
        self.assertLess(lift["low"], lift["lift"])
        self.assertGreater(lift["high"], lift["lift"])
        self.assertAlmostEqual(lift["lift"], 0.075, places=3)

    def test_wider_interval_on_smaller_samples(self):
        big = engine.difference_ci({"users": 100000, "conversions": 4200}, {"users": 100000, "conversions": 4600})
        small = engine.difference_ci({"users": 10000, "conversions": 420}, {"users": 10000, "conversions": 460})
        self.assertGreater(small["high"] - small["low"], big["high"] - big["low"])


class DecisionTests(unittest.TestCase):
    def test_ship_needs_significance_positive_lift_and_clean_guardrails(self):
        self.assertEqual(engine.decide({"p": 0.01, "lift": 0.05, "guardrail_breached": False}), "ship")

    def test_a_guardrail_breach_blocks_the_ship(self):
        self.assertEqual(engine.decide({"p": 0.001, "lift": 0.09, "guardrail_breached": True}), "hold")

    def test_significant_negative_lift_stops(self):
        self.assertEqual(engine.decide({"p": 0.002, "lift": -0.03, "guardrail_breached": False}), "stop")

    def test_noise_keeps_running(self):
        self.assertEqual(engine.decide({"p": 0.4, "lift": 0.01, "guardrail_breached": False}), "keep running")

    def test_guardrail_direction_matters(self):
        higher_is_worse = engine.guardrail_status(6.2, 6.9, 1000, 1000, higher_is_worse=True, tolerance=0.02)
        lower_is_worse = engine.guardrail_status(6.2, 6.9, 1000, 1000, higher_is_worse=False, tolerance=0.02)
        self.assertTrue(higher_is_worse["breached"])
        self.assertFalse(lower_is_worse["breached"])


class SampleSizeTests(unittest.TestCase):
    def test_smaller_effects_need_more_users(self):
        small = engine.required_sample(0.042, 0.05)
        large = engine.required_sample(0.042, 0.20)
        self.assertGreater(small, large)
        self.assertGreater(small, 10000)

    def test_peeking_curve_is_cumulative(self):
        daily = [{"users": 1000, "conversions": 42}] * 10
        curve = engine.peeking_curve(daily, daily)
        self.assertEqual(len(curve["days"]), 10)
        self.assertIsNone(curve["first_crossing"])
        for row in curve["days"]:
            self.assertAlmostEqual(row["lift"], 0.0, places=6)


if __name__ == "__main__":
    unittest.main()

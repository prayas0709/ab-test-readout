#!/usr/bin/env python3
"""Seeded experiments for the demo.

Two experiments, both with 30 days of daily counts:

  checkout-copy   a real, sizeable lift that also nudges a guardrail the wrong way
  pricing-banner  a null result, included because it is the case most readouts
                  get wrong: the p-value wanders under 0.05 mid-flight

Everything is generated; nothing here came from a real product.
"""
import json
import math
import pathlib
import random

random.seed(20261211)
ROOT = pathlib.Path(__file__).resolve().parent.parent


def daily(n_days, users_per_day, rate, drift=0.0):
    """Daily counts, drawn from a normal approximation to the binomial.

    The approximation keeps the generator fast and the variance realistic;
    every downstream statistic is computed from the counts, not from the rate.
    """
    out = []
    for day in range(n_days):
        users = int(random.gauss(users_per_day, users_per_day * 0.08))
        r = max(0.0, min(1.0, rate + drift * (day / n_days) + random.gauss(0, 0.0008)))
        sd = math.sqrt(users * r * (1 - r))
        conversions = max(0, min(users, int(round(users * r + random.gauss(0, sd)))))
        out.append({"users": users, "conversions": conversions})
    return out


def main():
    experiments = [
        {
            "id": "checkout-copy",
            "name": "Checkout button copy",
            "hypothesis": "Saying 'Start free trial' instead of 'Sign up' increases checkout completion.",
            "metric": "checkout_completion",
            "primary": "Checkout completion rate",
            "started": "2026-11-04",
            "days": 30,
            "control_daily": daily(30, 3400, 0.0420),
            "treatment_daily": daily(30, 3400, 0.0460),
            "guardrails": [
                {"name": "Revenue per visitor", "control": 812.4, "treatment": 806.1, "higher_is_worse": False, "tolerance": 0.01, "note": "INR, 30-day window"},
                {"name": "Support contacts per 1k users", "control": 4.10, "treatment": 4.14, "higher_is_worse": True, "tolerance": 0.02, "note": "tickets raised after signup"},
                {"name": "p95 page load (ms)", "control": 640, "treatment": 645, "higher_is_worse": True, "tolerance": 0.05, "note": "no front-end change shipped"},
            ],
            "segments": [
                {"name": "Mobile", "control": {"users": 61200, "conversions": 2410}, "treatment": {"users": 61100, "conversions": 2740}},
                {"name": "Desktop", "control": {"users": 40800, "conversions": 1790}, "treatment": {"users": 40900, "conversions": 1940}},
                {"name": "New visitors", "control": {"users": 71000, "conversions": 2980}, "treatment": {"users": 71200, "conversions": 3510}},
                {"name": "Returning", "control": {"users": 31000, "conversions": 1220}, "treatment": {"users": 30800, "conversions": 1170}},
            ],
            "mde_relative": 0.05,
        },
        {
            "id": "onboarding-tour",
            "name": "Onboarding tour v2",
            "hypothesis": "A shorter three-step tour increases week-1 activation.",
            "metric": "activation",
            "primary": "Week-1 activation rate",
            "started": "2026-11-22",
            "days": 30,
            "control_daily": daily(30, 2100, 0.183),
            "treatment_daily": daily(30, 2100, 0.190),
            "guardrails": [
                {"name": "Support contacts per 1k users", "control": 6.20, "treatment": 6.88, "higher_is_worse": True, "tolerance": 0.02, "note": "tickets raised in week 1"},
                {"name": "Revenue per visitor", "control": 740.0, "treatment": 742.5, "higher_is_worse": False, "tolerance": 0.01, "note": "INR, 30-day window"},
            ],
            "segments": [
                {"name": "Self-serve", "control": {"users": 42000, "conversions": 7690}, "treatment": {"users": 42100, "conversions": 7935}},
                {"name": "Sales-led", "control": {"users": 21000, "conversions": 3845}, "treatment": {"users": 20900, "conversions": 3945}},
            ],
            "mde_relative": 0.05,
        },
        {
            "id": "pricing-banner",
            "name": "Pricing page banner",
            "hypothesis": "A discount banner on the pricing page increases plan upgrades.",
            "metric": "upgrade_rate",
            "primary": "Plan upgrade rate",
            "started": "2026-11-18",
            "days": 30,
            "control_daily": daily(30, 1600, 0.0510),
            "treatment_daily": daily(30, 1600, 0.0515),
            "guardrails": [
                {"name": "Revenue per visitor", "control": 1180.0, "treatment": 1176.0, "higher_is_worse": False, "tolerance": 0.01, "note": "INR, 30-day window"},
                {"name": "Discount take-up", "control": 0.0, "treatment": 0.31, "higher_is_worse": True, "tolerance": 0.5, "note": "share of upgrades using a code"},
            ],
            "segments": [
                {"name": "Starter plan", "control": {"users": 26000, "conversions": 1210}, "treatment": {"users": 25900, "conversions": 1240}},
                {"name": "Growth plan", "control": {"users": 22000, "conversions": 1240}, "treatment": {"users": 22100, "conversions": 1255}},
            ],
            "mde_relative": 0.05,
        },
    ]
    (ROOT / "data" / "experiments.json").write_text(json.dumps(experiments, indent=1))
    print(f"{len(experiments)} experiments written")


if __name__ == "__main__":
    main()

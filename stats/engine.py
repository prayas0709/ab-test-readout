"""Experiment analysis: two-proportion tests, confidence intervals, guardrails,
a decision rule and the peeking problem, in plain Python.

No scipy. Normal quantiles come from an inverse-erf approximation, which is
accurate to about 1e-9 in the range used here.
"""
import math

Z_95 = 1.959963984540054


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def two_sided_p(z):
    return 2.0 * (1.0 - norm_cdf(abs(z)))


def z_test(control, treatment):
    """control/treatment are dicts with users and conversions."""
    n1, c1 = control["users"], control["conversions"]
    n2, c2 = treatment["users"], treatment["conversions"]
    p1, p2 = c1 / n1, c2 / n2
    pooled = (c1 + c2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return {"z": 0.0, "p": 1.0, "control_rate": p1, "treatment_rate": p2}
    z = (p2 - p1) / se
    return {"z": round(z, 4), "p": round(two_sided_p(z), 6), "control_rate": p1, "treatment_rate": p2}


def difference_ci(control, treatment, z=Z_95):
    """Wald interval for the absolute difference in rates (treatment - control)."""
    n1, c1 = control["users"], control["conversions"]
    n2, c2 = treatment["users"], treatment["conversions"]
    p1, p2 = c1 / n1, c2 / n2
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    diff = p2 - p1
    return {"low": diff - z * se, "high": diff + z * se, "se": se}


def relative_lift(control, treatment):
    """Relative lift with a delta-method interval: (p2-p1)/p1."""
    n1, c1 = control["users"], control["conversions"]
    n2, c2 = treatment["users"], treatment["conversions"]
    p1, p2 = c1 / n1, c2 / n2
    if p1 == 0:
        return {"lift": 0.0, "low": 0.0, "high": 0.0}
    lift = (p2 - p1) / p1
    se_rel = math.sqrt((p1 * (1 - p1) / n1) / (p1 ** 2) + (p2 * (1 - p2) / n2) / (p2 ** 2))
    return {"lift": lift, "low": lift - Z_95 * se_rel, "high": lift + Z_95 * se_rel}


def required_sample(control_rate, mde_relative, power=0.8, alpha=0.05):
    """Users per arm to detect a relative lift at the given power (normal approximation)."""
    p1 = control_rate
    p2 = p1 * (1 + mde_relative)
    if not (0 < p1 < 1) or not (0 < p2 < 1):
        return 0
    z_alpha = 1.959963984540054
    z_beta = 0.8416212335729143 if power == 0.8 else 1.2815515655446004
    p_bar = (p1 + p2) / 2
    numerator = (z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return int(math.ceil(numerator / ((p2 - p1) ** 2)))


def guardrail_status(control_value, treatment_value, control_n, treatment_n, higher_is_worse=True, tolerance=0.02):
    """Is a continuous guardrail metric moving the wrong way by more than tolerance?"""
    if control_value == 0:
        return {"change": 0.0, "breached": False}
    change = (treatment_value - control_value) / control_value
    wrong_way = change > tolerance if higher_is_worse else change < -tolerance
    return {"change": change, "breached": bool(wrong_way)}


def decide(result):
    """The rule the readout uses, in one place so it can be argued with."""
    if result["p"] < 0.05 and result["lift"] > 0 and not result["guardrail_breached"]:
        return "ship"
    if result["p"] < 0.05 and result["lift"] <= 0:
        return "stop"
    if result["guardrail_breached"]:
        return "hold"
    return "keep running"


def peeking_curve(daily_control, daily_treatment):
    """Cumulative p-value day by day: what you would have concluded if you
    checked every morning and stopped the first time p < 0.05."""
    out = []
    cum_c = {"users": 0, "conversions": 0}
    cum_t = {"users": 0, "conversions": 0}
    crossed = None
    for day, (c, t) in enumerate(zip(daily_control, daily_treatment), start=1):
        cum_c["users"] += c["users"]
        cum_c["conversions"] += c["conversions"]
        cum_t["users"] += t["users"]
        cum_t["conversions"] += t["conversions"]
        test = z_test(cum_c, cum_t)
        if crossed is None and test["p"] < 0.05:
            crossed = day
        out.append({
            "day": day,
            "p": test["p"],
            "lift": (cum_t["conversions"] / cum_t["users"]) / (cum_c["conversions"] / cum_c["users"]) - 1,
        })
    return {"days": out, "first_crossing": crossed}

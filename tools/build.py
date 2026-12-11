#!/usr/bin/env python3
"""Turn the raw experiments into everything the readout page shows."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "stats"))

import engine      # noqa: E402


def totals(daily):
    return {"users": sum(d["users"] for d in daily), "conversions": sum(d["conversions"] for d in daily)}


def analyse(experiment):
    control = totals(experiment["control_daily"])
    treatment = totals(experiment["treatment_daily"])
    test = engine.z_test(control, treatment)
    lift = engine.relative_lift(control, treatment)
    diff_ci = engine.difference_ci(control, treatment)

    guardrails = []
    breached = False
    for g in experiment["guardrails"]:
        status = engine.guardrail_status(g["control"], g["treatment"], control["users"], treatment["users"],
                                         higher_is_worse=g["higher_is_worse"], tolerance=g["tolerance"])
        breached = breached or status["breached"]
        guardrails.append({**g, "change": status["change"], "breached": status["breached"]})

    result = {"p": test["p"], "lift": lift["lift"], "guardrail_breached": breached}
    decision = engine.decide(result)

    segments = []
    for seg in experiment["segments"]:
        seg_test = engine.z_test(seg["control"], seg["treatment"])
        seg_lift = engine.relative_lift(seg["control"], seg["treatment"])
        segments.append({
            "name": seg["name"],
            "control_rate": seg_test["control_rate"],
            "treatment_rate": seg_test["treatment_rate"],
            "lift": seg_lift["lift"],
            "p": seg_test["p"],
            "significant": seg_test["p"] < 0.05,
        })

    peeking = engine.peeking_curve(experiment["control_daily"], experiment["treatment_daily"])
    needed = engine.required_sample(test["control_rate"], experiment["mde_relative"])

    rationale = []
    if decision == "ship":
        rationale.append(f"The lift is real: {lift['lift'] * 100:+.1f}% with a 95% interval of "
                         f"{lift['low'] * 100:+.1f}% to {lift['high'] * 100:+.1f}%, and every guardrail held.")
    elif decision == "hold":
        worst = max((g for g in guardrails if g["breached"]), key=lambda g: abs(g["change"]))
        rationale.append(f"The primary metric moved well ({lift['lift'] * 100:+.1f}%), but {worst['name'].lower()} "
                         f"moved {worst['change'] * 100:+.1f}% against a {worst['tolerance'] * 100:.0f}% tolerance. "
                         "Hold the rollout until that is explained, not ignored.")
    elif decision == "stop":
        rationale.append("The treatment is significantly worse. Stop it and keep the control.")
    else:
        rationale.append(f"Not enough evidence: p = {test['p']:.2f}, and the interval on the lift "
                         f"({lift['low'] * 100:+.1f}% to {lift['high'] * 100:+.1f}%) still contains zero. "
                         f"At this base rate the test needs about {needed:,} users per arm to detect a "
                         f"{experiment['mde_relative'] * 100:.0f}% relative change.")
    if peeking["first_crossing"]:
        rationale.append(f"A daily peek would have called it on day {peeking['first_crossing']}; "
                         "that is why the rule is fixed-horizon, not look-until-significant.")

    return {
        "id": experiment["id"],
        "name": experiment["name"],
        "hypothesis": experiment["hypothesis"],
        "primary": experiment["primary"],
        "started": experiment["started"],
        "days": experiment["days"],
        "control": control,
        "treatment": treatment,
        "control_rate": test["control_rate"],
        "treatment_rate": test["treatment_rate"],
        "p": test["p"],
        "z": test["z"],
        "lift": lift["lift"],
        "lift_low": lift["low"],
        "lift_high": lift["high"],
        "diff_low": diff_ci["low"],
        "diff_high": diff_ci["high"],
        "decision": decision,
        "rationale": rationale,
        "guardrails": guardrails,
        "segments": segments,
        "peeking": peeking,
        "required_per_arm": needed,
    }


def main():
    experiments = json.loads((ROOT / "data" / "experiments.json").read_text())
    out = [analyse(e) for e in experiments]
    (ROOT / "data" / "readout.json").write_text(json.dumps(out, indent=1))
    for e in out:
        print(f"{e['id']}: {e['decision']} · lift {e['lift'] * 100:+.2f}% · p {e['p']:.4g} · "
              f"first crossing {e['peeking']['first_crossing']}")


if __name__ == "__main__":
    main()

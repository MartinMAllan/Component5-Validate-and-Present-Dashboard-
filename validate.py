import pandas as pd
from scipy.stats import spearmanr


def validate(groups, benchmark, min_pairs=5):
    merged = groups.merge(benchmark, on=["rsa_region", "skill_group"], how="inner")
    rows = []
    for region, grp in merged.groupby("rsa_region"):
        n = len(grp)
        if n < min_pairs:
            rows.append({"rsa_region": region, "pairs": n, "spearman_rho": None, "p_value": None,
                         "verdict": "too few pairs"})
            continue
        rho, p = spearmanr(grp["gap"], grp["benchmark_score"])
        verdict = "agrees" if rho > 0 and p < 0.05 else "disagrees" if rho < 0 and p < 0.05 else "weak or no agreement"
        rows.append({"rsa_region": region, "pairs": n, "spearman_rho": round(float(rho), 3),
                     "p_value": round(float(p), 4), "verdict": verdict})
    return pd.DataFrame(rows, columns=["rsa_region", "pairs", "spearman_rho", "p_value", "verdict"]), merged


def quality_gate(report, thresholds):
    clean = report[report["stage"] == "clean"]
    rows = []
    for _, r in clean.iterrows():
        for metric, limit in thresholds.items():
            value = r.get(metric)
            passed = value is not None and pd.notna(value) and float(value) <= float(limit)
            rows.append({"snapshot": r["snapshot"], "check": metric, "value": value, "limit": limit,
                         "result": "PASS" if passed else "FAIL"})
    return pd.DataFrame(rows, columns=["snapshot", "check", "value", "limit", "result"])


def score_risks(risks):
    r = risks.copy()
    r["score"] = r["likelihood"] * r["impact"]
    r["rating"] = pd.cut(r["score"], [0, 6, 12, 25], labels=["Low", "Medium", "High"]).astype(str)
    return r.sort_values("score", ascending=False)

from pathlib import Path

import pandas as pd

from data import ROOT, gap_dir, load_config, pick
from validate import quality_gate, score_risks, validate


def run(cfg, out_dir=None):
    out = Path(out_dir) if out_dir else ROOT / cfg["output_dir"]
    out.mkdir(parents=True, exist_ok=True)
    folder, sample = gap_dir(cfg)
    if sample:
        print("Gap-Analysis outputs not found, using sample_data instead.")
    bench_path, bench_sample = pick(cfg, "benchmark_input", "benchmark_sample")
    if bench_sample:
        print("No input/benchmark.csv found: validating against ILLUSTRATIVE placeholder values.")
    groups = pd.read_csv(folder / "gap_index_by_group.csv")
    results, merged = validate(groups, pd.read_csv(bench_path), cfg["min_validation_pairs"])
    results["benchmark_file"] = bench_path.name
    results.to_csv(out / "validation.csv", index=False)
    merged.to_csv(out / "validation_pairs.csv", index=False)

    q_path, q_sample = pick(cfg, "quality_report", "quality_sample")
    if q_sample:
        print("Data-Integration quality report not found, using sample_data instead.")
    gate = quality_gate(pd.read_csv(q_path), cfg["definition_of_done"])
    gate.to_csv(out / "quality_gate.csv", index=False)

    risks = score_risks(pd.read_csv(ROOT / cfg["governance_dir"] / "risk_register.csv"))
    risks.to_csv(out / "risk_register_scored.csv", index=False)

    print(results.to_string(index=False))
    print(f"Definition of Done: {(gate['result'] == 'PASS').sum()} of {len(gate)} checks passed")
    print(f"High risks: {(risks['rating'] == 'High').sum()}")
    print(f"Wrote {out / 'validation.csv'}")
    return results, gate


if __name__ == "__main__":
    run(load_config())

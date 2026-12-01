import json
import shutil
from datetime import datetime
from pathlib import Path

from data import ROOT, gap_dir, load_config, pick

GAP_FILES = ["gap_index.csv", "gap_index_by_group.csv", "trends.csv", "monthly_demand.csv", "forecasts.csv", "forecast_metrics.csv"]
OUT_FILES = ["validation.csv", "quality_gate.csv", "risk_register_scored.csv"]


def main():
    cfg = load_config()
    target = ROOT / cfg["deploy_dir"]
    folder, gap_sample = gap_dir(cfg)
    if gap_sample:
        raise SystemExit("Gap-Analysis outputs not found. Run the pipeline first, then export.")
    (target / "gap").mkdir(parents=True, exist_ok=True)
    copied = []
    for name in GAP_FILES:
        if (folder / name).exists():
            shutil.copy2(folder / name, target / "gap" / name)
            copied.append(f"gap/{name}")
    out = ROOT / cfg["output_dir"]
    for name in OUT_FILES:
        if (out / name).exists():
            shutil.copy2(out / name, target / name)
            copied.append(name)
    _, bench_sample = pick(cfg, "benchmark_input", "benchmark_sample")
    meta = {"exported_at": datetime.now().strftime("%d %b %Y %H:%M"), "files": copied,
            "benchmark_placeholder": bench_sample, "contains_advert_text": False}
    (target / "export_info.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    size = sum(p.stat().st_size for p in target.rglob("*") if p.is_file()) / 1e6
    print(f"Exported {len(copied)} files ({size:.1f} MB) to {target} for the online dashboard")


if __name__ == "__main__":
    main()

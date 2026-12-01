from datetime import datetime
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent

REGION_CENTRES = {
    "Aberdeen City and Shire": (57.15, -2.30),
    "Ayrshire": (55.45, -4.60),
    "Edinburgh and South East Scotland": (55.95, -3.20),
    "Forth Valley": (56.05, -3.90),
    "Glasgow City Region": (55.86, -4.25),
    "Highlands and Islands": (57.50, -5.00),
    "South of Scotland": (55.20, -3.50),
    "Tayside": (56.50, -3.20),
}


def load_config(path=ROOT / "config.yaml"):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def gap_dir(cfg):
    p = ROOT / cfg["gap_dir"]
    if (p / "gap_index.csv").exists():
        return p, False
    deployed = ROOT / cfg.get("deploy_dir", "deploy_data") / "gap"
    if (deployed / "gap_index.csv").exists():
        return deployed, False
    return ROOT / cfg["gap_sample_dir"], True


def output_file(cfg, name):
    p = ROOT / cfg["output_dir"] / name
    return p if p.exists() else ROOT / cfg.get("deploy_dir", "deploy_data") / name


def pick(cfg, key, sample_key):
    p = ROOT / cfg[key]
    return (p, False) if p.exists() else (ROOT / cfg[sample_key], True)


def read(path, **kw):
    path = Path(path)
    try:
        return pd.read_csv(path, **kw) if path.exists() else pd.DataFrame()
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def last_updated(path):
    path = Path(path)
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%d %b %Y %H:%M") if path.exists() else "n/a"


def deployed_time(cfg):
    if (ROOT / cfg["gap_dir"] / "gap_index.csv").exists():
        return None
    info = ROOT / cfg.get("deploy_dir", "deploy_data") / "export_info.json"
    if info.exists():
        import json
        return json.loads(info.read_text(encoding="utf-8")).get("exported_at")
    return None


def load_all(cfg):
    folder, gap_sample = gap_dir(cfg)
    out = ROOT / cfg["output_dir"]
    gov = ROOT / cfg["governance_dir"]
    return {
        "gap_dir": folder,
        "gap_sample": gap_sample,
        "gaps": read(folder / "gap_index.csv"),
        "groups": read(folder / "gap_index_by_group.csv"),
        "trends": read(folder / "trends.csv"),
        "monthly": read(folder / "monthly_demand.csv", dtype={"month": str}),
        "forecasts": read(folder / "forecasts.csv", dtype={"month": str}),
        "metrics": read(folder / "forecast_metrics.csv"),
        "validation": read(output_file(cfg, "validation.csv")),
        "quality_gate": read(output_file(cfg, "quality_gate.csv")),
        "risks": read(output_file(cfg, "risk_register_scored.csv")),
        "raci": read(gov / "raci.csv"),
        "updated": deployed_time(cfg) or last_updated(folder / "gap_index.csv"),
    }


def region_map_frame(gaps):
    rows = []
    for region, (lat, lon) in REGION_CENTRES.items():
        sub = gaps[gaps["rsa_region"] == region]
        top = sub.sort_values("gap", ascending=False).head(1)
        rows.append({"rsa_region": region, "lat": lat, "lon": lon,
                     "postings": int(sub["region_postings"].max()) if not sub.empty else 0,
                     "top_gap_skill": top["skill"].iloc[0] if not top.empty else ""})
    df = pd.DataFrame(rows)
    df["size"] = 2000 + 2.5 * df["postings"].clip(upper=10000)
    return df

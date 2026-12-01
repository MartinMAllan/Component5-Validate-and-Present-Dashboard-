import pandas as pd

from data import ROOT, load_config
from run_validation import run
from validate import quality_gate, score_risks, validate


def test_spearman_perfect_agreement():
    groups = pd.DataFrame({"rsa_region": ["X"] * 5, "skill_group": list("abcde"), "gap": [5, 4, 3, 2, 1]})
    bench = pd.DataFrame({"rsa_region": ["X"] * 5, "skill_group": list("abcde"), "benchmark_score": [50, 40, 30, 20, 10]})
    results, _ = validate(groups, bench, min_pairs=5)
    assert results.loc[0, "spearman_rho"] == 1.0 and results.loc[0, "verdict"] == "agrees"


def test_quality_gate():
    report = pd.DataFrame([{"snapshot": "s", "stage": "clean", "missing_employer": 0.2}])
    gate = quality_gate(report, {"missing_employer": 0.05})
    assert gate.loc[0, "result"] == "FAIL"


def test_risk_scoring():
    r = score_risks(pd.DataFrame({"likelihood": [5, 1], "impact": [4, 2]}))
    assert list(r["rating"]) == ["High", "Low"]


def test_run_validation_on_sample(tmp_path):
    cfg = load_config()
    cfg["gap_dir"] = "missing"
    cfg["quality_report"] = "missing.csv"
    results, gate = run(cfg, tmp_path)
    assert (tmp_path / "validation.csv").exists() and not gate.empty


def test_dashboard_renders():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value == "Regional skill gaps in Scotland"


def test_dashboard_uses_deploy_data_when_outputs_missing():
    from data import gap_dir, load_all
    cfg = load_config()
    cfg["gap_dir"] = "missing"
    cfg["output_dir"] = "missing_output"
    folder, sample = gap_dir(cfg)
    if (ROOT / cfg["deploy_dir"] / "gap" / "gap_index.csv").exists():
        assert folder.name == "gap" and not sample
        d = load_all(cfg)
        assert not d["gaps"].empty and not d["validation"].empty

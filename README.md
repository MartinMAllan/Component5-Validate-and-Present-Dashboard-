# Component 5: Validation and Dashboard

Validates the gap index against official benchmarks with Spearman correlation, checks Component 1's data against the Definition of Done, and scores the project risk register. It presents regional gaps, trends, forecasts and governance in an interactive Streamlit dashboard.

**Owner:** Akinfenwa Temitope Sarah
**Input:** `../Gap-Analysis/output/` and `../Data-Integration/output/quality_report.csv`; benchmark in `input/benchmark.csv`
**Output:** `output/validation.csv` and the dashboard

If the input above is missing, the component uses `sample_data/` instead so it can run on its own.

---

## 1. Create and activate a virtual environment

Windows:

```
python -m venv .venv
.venv\Scripts\activate.bat
```

macOS / Linux:

```
python3 -m venv .venv
source .venv/bin/activate
```

## 2. Install libraries

```
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 3. Run the tests

```
python -m pytest
```

Each test prints its own result, and a summary line appears at the end.

## 4. Run

```
python run_validation.py
python make_reports.py
python -m streamlit run dashboard.py
```

Then open http://localhost:8501

### Desktop app (frosted-glass design, optional)

The same dashboard is also available as a desktop app built with CustomTkinter and Pillow, designed for 4K screens and usable down to 1920×1080. It reads the same files as the web dashboard, so run `python run_validation.py` first.

```
cd desktop
python -m pip install -r requirements.txt
python -m pytest
python main.py
```

On Linux, Tkinter may need installing first (for example `sudo apt install python3-tk`). To use a real workspace photo as the background, save it as `desktop/assets/workspace.jpg`; otherwise a warm gradient is generated. Set `user_name` in `config.yaml` to change the greeting.

`make_reports.py` saves the charts (300 dpi PNG), results tables and test results for the dissertation to `reports/`. Charts built on sample or placeholder data carry a red note saying so.

## 5. One-step setup (optional)

Windows: `setup_and_run.bat`
macOS / Linux: `bash setup_and_run.sh`

These scripts create the environment, install the libraries, run the tests, run the component and write the reports.

## Folder structure

```
Dashboard/
├── README.md
├── requirements.txt
├── setup_and_run.bat
├── setup_and_run.sh
├── run_validation.py    entry point: validation, quality gate and risk scoring
├── desktop/                CustomTkinter desktop version (main.py, theme.py, glass.py, widgets.py, screens/, assets/, tests/)
├── .streamlit/config.toml  turns off Streamlit's first-run email prompt and usage statistics
├── export_deploy_data.py   copies aggregated results to deploy_data/ for the online dashboard
├── deploy_data/           aggregated tables read by the online dashboard (committed to GitHub)
├── dashboard.py         Streamlit dashboard
├── validate.py          Spearman validation, Definition of Done checks, risk scoring
├── data.py              loads component outputs, with sample fallbacks and region map points
├── config.yaml          paths, version and Definition of Done thresholds
├── governance/          risk_register.csv and raci.csv
├── input/               benchmark.csv (real survey figures)
├── sample_data/         fallback inputs: sample gap outputs, quality report, ILLUSTRATIVE benchmark
├── make_reports.py      writes charts, tables and test results to reports/
├── report_style.py      shared chart style (warm palette, 300 dpi)
├── reports/             charts, tables and test results for the dissertation
├── output/              files this component produces
└── tests/
    ├── conftest.py
    └── test_dashboard.py
```

## Outputs

| File | Description |
|---|---|
| `output/validation.csv` | Spearman rho, p-value and verdict per region |
| `output/validation_pairs.csv` | gap and benchmark values that were compared |
| `output/quality_gate.csv` | PASS or FAIL for each Definition of Done check |
| `output/risk_register_scored.csv` | risks scored by likelihood times impact and rated Low, Medium or High |

| `reports/reports_index.csv` | list of every chart and table in `reports/`, with what it shows and whether it uses real or sample data |
| `reports/test_results.txt` | full test output; `test_summary.csv` and `test_cases.csv` summarise it |

## Run order

This is the last component. It runs after **Gap Analysis (Component 4)**.

## Notes

- `sample_data/benchmark_ILLUSTRATIVE.csv` holds **placeholder values, not survey data**. Create `input/benchmark.csv` with the columns `rsa_region,skill_group,benchmark_score,source` from the Employer Skills Survey 2024 or shortage lists before reporting validation results.
- Edit `governance/risk_register.csv` and `governance/raci.csv` as the project runs; the dashboard reads them on every refresh.

## Troubleshooting

- **"Fatal error in launcher"** or **"cannot import name"** from pip: delete `.venv`, create it again, and always use `python -m pip`.
- **Input not found:** run the previous component first, or the sample data will be used.
- **Streamlit asks for an email address:** leave it blank and press Enter. `.streamlit/config.toml` normally prevents this prompt.
- **Access denied** when deleting `.venv`: close the editor, or move the project out of OneDrive.

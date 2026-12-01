#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest
python run_validation.py
python make_reports.py
python export_deploy_data.py
(sleep 5; python -m webbrowser http://localhost:8501 >/dev/null 2>&1) &
echo "Dashboard running at http://localhost:8501  (press Ctrl+C to stop)"
python -m streamlit run dashboard.py

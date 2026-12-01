@echo off
setlocal
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
python -m pytest
if errorlevel 1 exit /b 1
python run_validation.py
if errorlevel 1 exit /b 1
python make_reports.py
if errorlevel 1 exit /b 1
python export_deploy_data.py
if errorlevel 1 exit /b 1
start "" /b cmd /c "timeout /t 5 /nobreak >nul & python -m webbrowser http://localhost:8501"
echo Dashboard running at http://localhost:8501  (press Ctrl+C to stop)
python -m streamlit run dashboard.py
endlocal

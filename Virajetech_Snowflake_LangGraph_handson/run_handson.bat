@echo off
REM Virajetech hands-on launcher. Double click this file. No AI tool is needed.
REM Mode: MOCK (free, offline, fixed answers). For Snowflake use run_handson_aws.bat
setlocal
cd /d "%~dp0"
title Virajetech Snowflake Hands-on

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is not installed. Install it from python.org and tick "Add to PATH".
  pause
  exit /b 1
)
if not exist .venv (
  echo Step 1 of 4: creating a private Python folder .venv
  python -m venv .venv
  if errorlevel 1 goto :fail
)
call .venv\Scripts\activate.bat
echo Step 2 of 4: installing packages
python -m pip install -q -r requirements.txt
if errorlevel 1 goto :fail
echo Step 3 of 4: running the tests
python -m pytest -q
if errorlevel 1 goto :fail
echo Step 4 of 4: starting the app in MOCK mode
set APP_MODE=mock
echo Open http://localhost:3333 . Press Ctrl+C in this window to stop.
python -m streamlit run app\app.py --server.port 3333 --server.headless false --browser.gatherUsageStats false
pause
exit /b 0
:fail
echo Something went wrong. Take a screenshot of this window and send it to your trainer.
pause
exit /b 1

@echo off
REM LIVE mode: real Snowflake and real Groq. The file name follows the Virajetech standard.
REM This can cost money or trial credits. Run sql\cleanup.sql when class ends.
setlocal
cd /d "%~dp0"
title Virajetech Snowflake Hands-on (LIVE)
if not exist .venv (
  echo Please run run_handson.bat once first. It creates the .venv folder.
  pause
  exit /b 1
)
if not exist .env (
  echo Copy .env.example to .env and fill in your own values first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
echo WARNING: LIVE mode uses your Snowflake credits and your Groq account.
echo Setup note: the first time, run  python app\setup_db.py  with a role that can create a database.
pause
set APP_MODE=auto
python -m streamlit run app\app.py --server.port 3333 --server.headless false --browser.gatherUsageStats false
pause

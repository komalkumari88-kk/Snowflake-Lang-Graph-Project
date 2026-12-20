@echo off
REM Runs code standard check, then unit, integration and database tests.
setlocal
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt

echo --- Code standard (ruff) ---
python -m ruff check .
if errorlevel 1 goto :bad
python -m ruff format --check .
if errorlevel 1 goto :bad

echo --- Tests (unit, integration, database) ---
python -m pytest -v
if errorlevel 1 goto :bad

echo ALL CHECKS PASSED
pause
exit /b 0
:bad
echo CHECKS FAILED. Read the message above.
pause
exit /b 1

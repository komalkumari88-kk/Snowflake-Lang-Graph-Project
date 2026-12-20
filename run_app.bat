@echo off
setlocal
cd /d "%~dp0"

REM Ensure Streamlit does not block on the first-run email prompt
if not exist "%USERPROFILE%\.streamlit" mkdir "%USERPROFILE%\.streamlit" >nul 2>&1
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
    > "%USERPROFILE%\.streamlit\credentials.toml" (
        echo [general]
        echo email = ""
    )
)

set "PYTHON_EXE="
if exist ".venv-agent\python.exe" (
    set "PYTHON_EXE=.venv-agent\python.exe"
    set "PATH=%~dp0.venv-agent\Library\bin;%~dp0.venv-agent\Scripts;%PATH%"
) else if exist "venv\Scripts\python.exe" (
    set "PYTHON_EXE=venv\Scripts\python.exe"
) else (
    set "PYTHON_EXE=python"
)

echo Starting Snowflake LangGraph Agent on http://localhost:4444 ...
start "" /b cmd /c "timeout /t 3 /nobreak >nul && start "" http://localhost:4444"

"%PYTHON_EXE%" -m streamlit run app.py --server.port 4444 --server.headless true --browser.gatherUsageStats false
if errorlevel 1 (
    echo.
    echo Failed to start the Streamlit app. Check the error above.
    pause
)

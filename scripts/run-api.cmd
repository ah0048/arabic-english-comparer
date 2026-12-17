@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Missing .venv. Follow the installation steps in README.md first.
    exit /b 1
)
set "NAME_MATCHING_UI=0"
echo Starting API only. Default Swagger URL: http://127.0.0.1:8000/docs
echo Press Ctrl+C to stop. Extra Uvicorn arguments may be supplied after this script.
".venv\Scripts\python.exe" -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 %*
exit /b %ERRORLEVEL%

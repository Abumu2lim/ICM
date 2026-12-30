@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating environment...
    python -m venv .venv || goto :fail
)

.venv\Scripts\python.exe -c "import fastapi, uvicorn, httpx, numpy, tiktoken" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies, first run only...
    .venv\Scripts\python.exe -m pip install -e ".[tokens]" || goto :fail
)

if not exist ".env" copy ".env.example" ".env" >nul

.venv\Scripts\python.exe -m icm.cli doctor || echo LM Studio is not reachable. Start its server, the proxy will still run.
.venv\Scripts\python.exe -m icm.cli proxy
pause
exit /b

:fail
echo Setup failed. Check that Python 3.11+ is installed and on PATH.
pause
exit /b 1

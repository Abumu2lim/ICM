@echo off
if not exist "%~dp0.venv\Scripts\icm.exe" (
    echo Run install.bat first.
    pause
    exit /b 1
)
"%~dp0.venv\Scripts\icm.exe" proxy
pause

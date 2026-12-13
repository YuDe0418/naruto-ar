@echo off
setlocal
cd /d "%~dp0"
if not exist ".ar-venv\Scripts\python.exe" (
    echo Run start-ar.bat --prepare first.
    pause
    exit /b 1
)
".ar-venv\Scripts\python.exe" -X utf8 -m tools.vfx_preview
if errorlevel 1 pause

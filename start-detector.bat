@echo off
setlocal
cd /d "%~dp0"
call start-ar.bat --prepare
if errorlevel 1 exit /b 1
".ar-venv\Scripts\python.exe" -X utf8 -m tools.landmarks.detect %*
if not errorlevel 1 exit /b 0
echo Landmark Detector could not start. Check the message above.
pause
exit /b 1

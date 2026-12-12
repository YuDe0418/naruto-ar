@echo off
setlocal
cd /d "%~dp0"
set "PY=.ar-venv\Scripts\python.exe"
if exist "%PY%" goto packages
where py >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv .ar-venv
if not errorlevel 1 goto packages
:fallback
python -m venv .ar-venv
if errorlevel 1 goto failed
:packages
if not exist ".ar-venv\ar-packages.txt" goto install
fc /b requirements-ar.txt ".ar-venv\ar-packages.txt" >nul
if not errorlevel 1 goto launch
:install
"%PY%" -m pip install --disable-pip-version-check -r requirements-ar.txt
if errorlevel 1 goto failed
copy /y requirements-ar.txt ".ar-venv\ar-packages.txt" >nul
:launch
"%PY%" -X utf8 main.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo NarutoAR could not start. Check the error above.
pause
exit /b 1

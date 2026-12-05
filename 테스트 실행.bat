@echo off
setlocal
rem Works from any folder: this file moves to its own folder first.
cd /d "%~dp0"
set "PLAYWRIGHT_BROWSERS_PATH=%USERPROFILE%\.playwright-browsers"

rem First run after download: make the Python environment (.venv) in this folder.
if exist ".venv\Scripts\python.exe" goto packages
echo [Setup] First run. Creating the Python environment. This takes a few minutes.
py -3.13 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" goto nopython

:packages
.venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
dir /b /ad "%PLAYWRIGHT_BROWSERS_PATH%\chromium*" >nul 2>nul
if not errorlevel 1 goto run
echo [Setup] Downloading the test browser (Chromium).
.venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 goto failed

:run
.venv\Scripts\python.exe run_tests.py %*
goto end

:nopython
echo [Error] Python is not installed. Install Python 3.13 from https://www.python.org/downloads/
echo         (check "Add python.exe to PATH"), then run this file again.
goto end

:failed
echo [Error] Setup failed. Check the internet connection and run this file again.

:end
pause
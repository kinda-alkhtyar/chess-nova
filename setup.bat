@echo off
setlocal
cd /d "%~dp0"
python -c "import sys; assert sys.version_info[:2] in ((3,12),(3,13)), 'Python 3.12 or 3.13 required'"
if errorlevel 1 goto fail
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if errorlevel 1 goto fail
if not exist .env copy .env.example .env >nul
.venv\Scripts\python.exe -m flask --app run:app db upgrade
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip check
if errorlevel 1 goto fail
echo Setup complete. Run run.bat to start CHESS ARENA.
exit /b 0
:fail
echo Setup failed. Check the message above.
exit /b 1

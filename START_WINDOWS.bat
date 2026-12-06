@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto fail
)
.venv\Scripts\python.exe -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11 or newer is required'"
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -e .
if errorlevel 1 goto fail
if not exist .env copy .env.example .env >nul
.venv\Scripts\python.exe -m citationcop
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Setup did not complete. Install Python 3.11 or newer and check the error above.
echo First-time dependency installation needs internet access. No LLM key is needed for offline mode.
pause
exit /b 1

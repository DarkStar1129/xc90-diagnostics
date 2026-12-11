@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYLAUNCHER_ALLOW_INSTALL="
py -3.14-64 -c "import sys, struct, tkinter, sqlite3; sys.exit(0 if sys.version_info[:2] == (3,14) and struct.calcsize('P')*8 == 64 else 1)" >nul 2>&1
if errorlevel 1 (
  echo Python 3.14 64-bit with Tk and SQLite is required. See current release notes.
  if defined XC90_PAUSE_ON_EXIT pause
  exit /b 1
)
py -3.14-64 runtime_preflight.py --role collector %*
set "XC90_RC=%ERRORLEVEL%"
if defined XC90_PAUSE_ON_EXIT pause
exit /b %XC90_RC%

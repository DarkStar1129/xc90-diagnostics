@echo off
setlocal
cd /d "%~dp0"
set "PYLAUNCHER_ALLOW_INSTALL="
py -3.14-32 -c "import sys, struct, tkinter, sqlite3; sys.exit(0 if sys.version_info[:2] == (3,14) and struct.calcsize('P')*8 == 32 else 1)" >nul 2>&1
if errorlevel 1 (
  echo Python 3.14 32-bit with Tk and SQLite is required. See current release notes.
  pause
  exit /b 1
)
py -3.14-32 main.py %*
set "XC90_RC=%ERRORLEVEL%"
if not "%XC90_RC%"=="0" pause
exit /b %XC90_RC%

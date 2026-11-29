@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3.8-32 -c "import sys; assert sys.version_info >= (3,8)" >nul 2>nul
  if not errorlevel 1 (
    py -3.8-32 vida_research.py --confirm-script %*
    goto done
  )
)
if exist "%LocalAppData%\Programs\Python\Python38-32\python.exe" (
  "%LocalAppData%\Programs\Python\Python38-32\python.exe" vida_research.py --confirm-script %*
  goto done
)
if exist "C:\Python38-32\python.exe" (
  "C:\Python38-32\python.exe" vida_research.py --confirm-script %*
  goto done
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys; assert sys.version_info >= (3,8)" >nul 2>nul
  if not errorlevel 1 (
    python vida_research.py --confirm-script %*
    goto done
  )
)
echo Python 3.8 or newer was not found on PATH. Use the existing Workbench Python interpreter.
echo Example: "C:\Python38-32\python.exe" vida_research.py
exit /b 1
:done
set "XC90_RC=%ERRORLEVEL%"
pause
exit /b %XC90_RC%

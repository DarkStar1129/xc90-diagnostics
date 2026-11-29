@echo off
setlocal
cd /d "%~dp0"
py -3.8-32 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto use_launcher
if exist "%LocalAppData%\Programs\Python\Python38-32\python.exe" goto use_local
if exist "C:\Python38-32\python.exe" goto use_fixed
python -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3,8) else 1)" >nul 2>&1
if not errorlevel 1 goto use_path
echo Python with Tk was not found.
echo Install Python 3.8.10, Windows installer 32-bit, from python.org.
echo Include Tcl/Tk and the Python launcher. See START_HERE.txt.
pause
exit /b 1
:use_launcher
py -3.8-32 main.py
goto done
:use_local
"%LocalAppData%\Programs\Python\Python38-32\python.exe" main.py
goto done
:use_fixed
"C:\Python38-32\python.exe" main.py
goto done
:use_path
python main.py
:done
if errorlevel 1 pause
endlocal

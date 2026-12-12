@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not defined XC90_PAUSE_ON_EXIT if "%~1"=="" set "XC90_PAUSE_ON_EXIT=1"
call START_EXPANDED_RESEARCH.bat --service-catalog %*
exit /b %ERRORLEVEL%

@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not defined XC90_PAUSE_ON_EXIT if "%~1"=="" set "XC90_PAUSE_ON_EXIT=1"
call START_VIDA_RESEARCH.bat --body-candidates --variant-ids 2015,1323,416,1604,573,1267,1722 %*
exit /b %ERRORLEVEL%

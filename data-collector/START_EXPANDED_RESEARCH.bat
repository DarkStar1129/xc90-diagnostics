@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call START_VIDA_RESEARCH.bat --body-candidates --variant-ids 2015,1323,416,1604,573,1267,1722 %*
exit /b %ERRORLEVEL%

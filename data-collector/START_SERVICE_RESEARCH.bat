@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call START_EXPANDED_RESEARCH.bat --service-catalog %*
exit /b %ERRORLEVEL%

@echo off
setlocal
cd /d "%~dp0"
call START_EXPANDED_RESEARCH.bat --service-catalog %*
exit /b %ERRORLEVEL%

@echo off
setlocal
cd /d "%~dp0"
"runtime\python.exe" -B -X utf8 portable.py %*
exit /b %errorlevel%

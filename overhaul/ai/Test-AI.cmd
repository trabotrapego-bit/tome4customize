@echo off
setlocal
cd /d "%~dp0..\.."
chcp 65001 >nul
py.exe -3.13 -B -X utf8 overhaul\ai\verify_ai.py %*
set "result=%ERRORLEVEL%"
if not "%result%"=="0" pause
exit /b %result%

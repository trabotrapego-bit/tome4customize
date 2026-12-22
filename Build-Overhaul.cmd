@echo off
setlocal
pushd "%~dp0" || exit /b 1
py.exe -3.13 -B tools\windows\build.py
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" if not defined TOME_NONINTERACTIVE pause
exit /b %rc%

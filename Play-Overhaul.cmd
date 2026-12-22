@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist "overhaul\bin\Debug\t-engine.exe" if exist ".win\ucrt64\bin\SDL2.dll" goto ready
call Build-Overhaul.cmd
if errorlevel 1 goto failed
:ready
py.exe -3.13 -B tools\windows\run.py
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" if not defined TOME_NONINTERACTIVE pause
exit /b %rc%
:failed
popd
exit /b 1

@echo off
setlocal
pushd "%~dp0" || exit /b 1
call Build-Overhaul.cmd
if errorlevel 1 (
  popd
  exit /b 1
)
py.exe -3.13 -B tools\windows\profiles.py --check
if errorlevel 1 goto finish
py.exe -3.13 -B tools\windows\check_ailments.py
if errorlevel 1 goto finish
py.exe -3.13 -B tools\windows\smoke.py
if errorlevel 1 goto finish
py.exe -3.13 -B tools\windows\combat_matrix.py
:finish
set "rc=%errorlevel%"
popd
if not defined TOME_NONINTERACTIVE pause
exit /b %rc%

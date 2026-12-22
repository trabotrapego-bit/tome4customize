@echo off
setlocal
pushd "%~dp0"
start "" pyw.exe -3.13 -B -X utf8 "tools\observer\runner.py" --open
popd

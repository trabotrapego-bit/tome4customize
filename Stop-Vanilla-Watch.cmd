@echo off
setlocal
pushd "%~dp0"
py.exe -3.13 -B -X utf8 "tools\observer\runner.py" --stop
popd

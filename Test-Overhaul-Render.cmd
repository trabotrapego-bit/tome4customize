@echo off
setlocal
pushd "%~dp0" || exit /b 1
call Build-Overhaul.cmd
if errorlevel 1 goto failed
rem Run the real GL visual comparison first, outside the measured A/B.
py.exe -3.13 -B overhaul\benchmarks\randboss\run_fixture.py --ticks 12 --densities 100 --render-modes both --render-checks --require-instancing --trace-every-step %*
if errorlevel 1 goto failed
rem A/B the same fixed fixture within one run. Supply --fixture PATH for
rem comparison with a previously saved baseline, and --ticks 120 if desired.
py.exe -3.13 -B overhaul\benchmarks\randboss\run_fixture.py --ticks 120 --densities 100 --render-modes legacy particle --require-instancing --trace-every-step --visual-check %*
:failed
set "rc=%errorlevel%"
popd
if not defined TOME_NONINTERACTIVE pause
exit /b %rc%

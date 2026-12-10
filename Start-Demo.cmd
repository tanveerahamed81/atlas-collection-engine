@echo off
setlocal
cd /d "%~dp0"
py -3 -m atlas_collector demo --output runs\demo
if errorlevel 3 goto fail
if errorlevel 2 goto view
if errorlevel 1 goto fail
:view
start "Atlas Collection Inspector" "runs\demo\index.html"
exit /b 0
:fail
echo The demo could not start. Python 3.11 or newer is required.
pause
exit /b 1

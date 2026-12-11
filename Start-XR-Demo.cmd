@echo off
setlocal
cd /d "%~dp0"
py -3 -m atlas_collector demo --platform iosxr --output runs\demo-xr-v0100
if errorlevel 3 goto fail
if errorlevel 2 goto view
if errorlevel 1 goto fail
:view
start "Atlas XR Collection Inspector" "runs\demo-xr-v0100\index.html"
exit /b 0
:fail
echo The XR demo could not start. Check the error above and Python 3.11 or newer.
echo If a saved snapshot uses another build, choose a new output folder.
pause
exit /b 1

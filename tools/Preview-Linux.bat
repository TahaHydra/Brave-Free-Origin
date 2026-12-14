@echo off
setlocal
title Brave Free Origin - Linux test - disposable Debian
echo Building the Linux test image with Brave. Docker Desktop must be running.
docker build -t bfo-linux-preview:local "%~dp0linux"
if errorlevel 1 goto failed
py -3 -I "%~dp0preview_linux.py"
if errorlevel 1 goto failed
exit /b 0

:failed
echo The Linux demo could not run. Check Docker Desktop and the message above.
pause
exit /b 1

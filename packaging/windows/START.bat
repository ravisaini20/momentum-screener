@echo off
setlocal
title Momentum Screener
if not exist "%~dp0runtime\python.exe" goto missing
if not exist "%~dp0app\app.py" goto missing
echo Momentum Screener
echo Login needs a KITE account (Zerodha).
echo.
"%~dp0runtime\python.exe" "%~dp0app\app.py"
if errorlevel 1 goto failed
exit /b 0
:missing
echo Some files are missing. Right-click the zip, choose Extract All,
echo then open the extracted folder and double-click START.bat there.
pause
exit /b 1
:failed
echo.
echo The screener stopped because of the problem shown above.
pause
exit /b 1

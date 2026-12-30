@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
"runtime\python.exe" -B -u -X utf8 "app\client.py" %*
set "result=%errorlevel%"
popd
if not "%result%"=="0" if "%~1"=="" pause
exit /b %result%

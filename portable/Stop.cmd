@echo off
setlocal
pushd "%~dp0" || exit /b 1
call .\Start.cmd --stop
set "result=%errorlevel%"
popd
if not "%result%"=="0" pause
exit /b %result%

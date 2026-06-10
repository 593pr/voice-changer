@echo off
chcp 65001 >nul
pushd "%~dp0"
echo Starting YCvoice server...
start /B python "%~dp0real_server.py"
timeout /t 5 /nobreak >nul
start http://localhost:18888
echo Server running at http://localhost:18888
echo Close this window to stop the server.
pause >nul

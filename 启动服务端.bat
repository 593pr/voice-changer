@echo off
chcp 65001 >nul
pushd "%~dp0"
echo =============================================
echo   YCvoice - ????????
echo   DSP?? x10 + AI????
echo   http://localhost:18888
echo =============================================
echo.
python "%~dp0real_server.py"
pause

@echo off
chcp 65001 >nul
title YCvoice 变声器

echo ===================================
echo    YCvoice 实时变声器 v1.0
echo ===================================
echo.

:: 检查 Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python 3.9+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] 正在安装依赖库...
pip install -r requirements.txt -q
if %errorlevel% neq 0 (
    echo [警告] 依赖安装可能不完整，尝试继续...
)

echo [2/4] 检查默认音频素材...
if not exist "default_audios" (
    echo 正在生成默认音频素材...
    python generate_default_audios.py
)

echo [3/4] 检查前端文件...
if not exist "client\demo\dist\index.html" (
    echo [提示] 首次使用需先构建前端，请稍候...
    cd client\demo
    call npm install --silent 2>nul
    call npx webpack --config webpack.prod.js 2>nul
    cd ..\..
)

echo [4/4] 启动服务器...
echo.
echo 请在浏览器打开: http://localhost:8000
echo 按 Ctrl+C 可停止服务器
echo ===================================
echo.

python real_server.py
pause

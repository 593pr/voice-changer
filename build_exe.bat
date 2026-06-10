@echo off
chcp 65001 >nul
title 打包 YCvoice

echo ===================================
echo    YCvoice 一键打包脚本
echo ===================================
echo.

:: 检查 PyInstaller
pip show pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo [1/3] 安装 PyInstaller...
    pip install pyinstaller -q
)

echo [2/3] 确认前端已构建...
if not exist "client\demo\dist\index.html" (
    echo 正在构建前端...
    cd client\demo
    call npm install --silent 2>nul
    call npx webpack --config webpack.prod.js 2>nul
    cd ..\..
)

echo [3/3] 开始打包 (耗时较长，请耐心等待)...
echo.
pyinstaller --clean --noconfirm YCvoice.spec

echo.
echo ===================================
if exist "dist\YCvoice.exe" (
    echo   打包成功!
    echo   输出: dist\YCvoice.exe
) else (
    echo   打包可能失败，请查看上方错误信息
)
echo ===================================
pause

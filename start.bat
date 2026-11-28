@echo off
chcp 65001 >nul
title PortableHub 便携应用管理中心

set "PYTHON_EXE=C:\pixi_env\.pixi\envs\default\python.exe"
set "APP_DIR=%~dp0"
set "URL=http://127.0.0.1:8765"

if not exist "%PYTHON_EXE%" (
    echo [错误] 未找到指定的 Python 环境: %PYTHON_EXE%
    pause
    exit /b 1
)

:: 检测服务是否已在运行（直连本机端口，不受系统代理影响），若已运行则直接打开浏览器
"%PYTHON_EXE%" -c "import socket, sys; s=socket.create_connection(('127.0.0.1', 8765), 0.5); s.close(); sys.exit(0)" >nul 2>&1
if %errorlevel%==0 (
    echo [PortableHub] 服务已在运行中，正在打开浏览器...
    start "" "%URL%"
    exit /b 0
)

echo ====================================================
echo   PortableHub 便携应用管理中心正在启动...
echo   Python: %PYTHON_EXE%
echo   访问地址: %URL%
echo   提示: 保持此窗口运行即可，关闭窗口将停止服务
echo ====================================================

:: 后台轮询本机 8765 端口就绪后立即自动打开默认浏览器
start "" /b "%PYTHON_EXE%" "%APP_DIR%open_browser.py"

cd /d "%APP_DIR%"
"%PYTHON_EXE%" "%APP_DIR%server.py"
if %errorlevel% neq 0 (
    echo.
    echo [错误] 服务器异常退出，错误码: %errorlevel%
    pause
)

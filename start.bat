@echo off
chcp 65001 >nul
title PortableHub 便携应用管理中心

:: ========== 端口配置（只需修改此处，所有模块自动同步） ==========
set "PORTABLEHUB_HOST=127.0.0.1"
set "PORTABLEHUB_PORT=18765"
:: ================================================================

set "PYTHON_EXE=C:\pixi_env\.pixi\envs\default\python.exe"
set "APP_DIR=%~dp0"
set "URL=http://%PORTABLEHUB_HOST%:%PORTABLEHUB_PORT%"

if not exist "%PYTHON_EXE%" (
    echo [错误] 未找到指定的 Python 环境: %PYTHON_EXE%
    pause
    exit /b 1
)

:: 检测目标端口状态: 0=PortableHub已在运行, 1=端口空闲, 2=被其他程序占用
"%PYTHON_EXE%" "%APP_DIR%open_browser.py" --check-port >nul 2>&1
set "PORT_STATE=%errorlevel%"

if "%PORT_STATE%"=="0" (
    echo [PortableHub] 服务已在运行中 ^(%URL%^)，正在打开浏览器...
    start "" "%URL%"
    exit /b 0
)

if "%PORT_STATE%"=="2" (
    echo [错误] 端口 %PORTABLEHUB_PORT% 已被本机其他程序占用！
    echo 请打开 %APP_DIR%start.bat 修改顶部的 PORTABLEHUB_PORT 为其他端口号。
    pause
    exit /b 1
)

echo ====================================================
echo   PortableHub 便携应用管理中心正在启动...
echo   Python: %PYTHON_EXE%
echo   访问地址: %URL%
echo   提示: 保持此窗口运行即可，关闭窗口将停止服务
echo ====================================================

:: 后台轮询本机端口就绪后自动打开默认浏览器
start "" /b "%PYTHON_EXE%" "%APP_DIR%open_browser.py"

cd /d "%APP_DIR%"
"%PYTHON_EXE%" "%APP_DIR%server.py"
if %errorlevel% neq 0 (
    echo.
    echo [错误] 服务器异常退出，错误码: %errorlevel%
    pause
)

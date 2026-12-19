@echo off
chcp 65001 >nul
title PortableHub 便携应用管理中心

:: ========== 端口配置（只需修改此处，所有模块自动同步） ==========
set "PORTABLEHUB_HOST=127.0.0.1"
set "PORTABLEHUB_PORT=18765"
:: ================================================================

set "WEB_DIR=%~dp0"
for %%I in ("%WEB_DIR%..") do set "ROOT_DIR=%%~fI\"

:: ========== Python 环境自动探测 ==========
:: 可通过环境变量 PORTABLEHUB_PYTHON 指定，否则依次查找 .venv -> pixi_env -> 系统 PATH 中的 python
set "PYTHON_EXE="
if defined PORTABLEHUB_PYTHON if exist "%PORTABLEHUB_PYTHON%" set "PYTHON_EXE=%PORTABLEHUB_PYTHON%"
if not defined PYTHON_EXE if exist "%ROOT_DIR%.venv\Scripts\python.exe" set "PYTHON_EXE=%ROOT_DIR%.venv\Scripts\python.exe"
if not defined PYTHON_EXE if exist "C:\pixi_env\.pixi\envs\default\python.exe" set "PYTHON_EXE=C:\pixi_env\.pixi\envs\default\python.exe"
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)
set "URL=http://%PORTABLEHUB_HOST%:%PORTABLEHUB_PORT%"

if not defined PYTHON_EXE (
    echo [错误] 未找到可用的 Python 解释器！请安装 Python 3.10+ 并执行 pip install -r requirements.txt
    echo        或设置环境变量 PORTABLEHUB_PYTHON 指向 python.exe。
    pause
    exit /b 1
)

:: 检测目标端口状态: 0=PortableHub已在运行, 1=端口空闲, 2=被其他程序占用
"%PYTHON_EXE%" "%WEB_DIR%open_browser.py" --check-port >nul 2>&1
set "PORT_STATE=%errorlevel%"

if "%PORT_STATE%"=="0" (
    echo [PortableHub] 服务已在运行中 ^(%URL%^)，正在打开浏览器...
    start "" "%URL%"
    exit /b 0
)

if "%PORT_STATE%"=="2" (
    echo [错误] 端口 %PORTABLEHUB_PORT% 已被本机其他程序占用！
    echo 请打开 %WEB_DIR%start.bat 修改顶部的 PORTABLEHUB_PORT 为其他端口号。
    pause
    exit /b 1
)

echo ====================================================
echo   PortableHub 便携应用管理中心 (Web 版) 正在启动...
echo   Python: %PYTHON_EXE%
echo   访问地址: %URL%
echo   提示: 保持此窗口运行即可，关闭窗口将停止服务
echo ====================================================

:: 后台轮询本机端口就绪后自动打开默认浏览器
start "" /b "%PYTHON_EXE%" "%WEB_DIR%open_browser.py"

cd /d "%ROOT_DIR%"
"%PYTHON_EXE%" "%WEB_DIR%server.py"
if %errorlevel% neq 0 (
    echo.
    echo [错误] 服务器异常退出，错误码: %errorlevel%
    pause
)

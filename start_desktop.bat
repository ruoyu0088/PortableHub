@echo off
chcp 65001 >nul
title PortableHub Desktop (Dear ImGui)

:: ========== Python 环境自动探测 ==========
set "PYTHON_EXE="
if defined PORTABLEHUB_PYTHON if exist "%PORTABLEHUB_PYTHON%" set "PYTHON_EXE=%PORTABLEHUB_PYTHON%"
if not defined PYTHON_EXE if exist "%~dp0.venv\Scripts\pythonw.exe" set "PYTHON_EXE=%~dp0.venv\Scripts\pythonw.exe"
if not defined PYTHON_EXE if exist "C:\pixi_env\.pixi\envs\default\pythonw.exe" set "PYTHON_EXE=C:\pixi_env\.pixi\envs\default\pythonw.exe"
if not defined PYTHON_EXE if exist "C:\pixi_env\.pixi\envs\default\python.exe" set "PYTHON_EXE=C:\pixi_env\.pixi\envs\default\python.exe"
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where pythonw 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    echo [错误] 未找到可用的 Python 解释器！请安装 Python 3.10+ 并执行 pip install -r requirements.txt（将从 PyPI 安装 imgui-kit 与 imgui-bundle）。
    pause
    exit /b 1
)

cd /d "%~dp0"
start "" "%PYTHON_EXE%" "%~dp0desktop_ui\main.py" %*

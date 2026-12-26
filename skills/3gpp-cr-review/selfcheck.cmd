@echo off
rem What to run first: this only answers "can this package be used right now?"
rem Optional flags: --install (fetch lxml if missing), --fast (skip test suites), --json <path>
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0scripts"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
where python >nul 2>nul
if errorlevel 1 (
  echo 没找到 python 命令。装 Python 3.9 或更新版本，安装时勾选 Add python.exe to PATH，然后重试。
  pause
  exit /b 1
)
python -m selfcheck %*
set RC=%ERRORLEVEL%
echo.
if not "%RC%"=="0" pause
exit /b %RC%

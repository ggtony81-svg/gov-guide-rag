@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
python verify.py %*
set CODE=%ERRORLEVEL%
echo.
echo 退出码 %CODE%（0 = 全部通过，2 = 有检查项未通过）
pause

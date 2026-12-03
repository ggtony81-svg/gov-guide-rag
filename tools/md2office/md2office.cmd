@echo off
rem md2office: convert Markdown to Word(.docx) / PDF.
rem Drag a .md file onto this file, or run from a terminal:
rem   md2office.cmd paper.md
rem   md2office.cmd paper.md -To pdf
rem   md2office.cmd docs\*.md -OutDir D:\out
rem Keep this file ASCII-only: cmd.exe reads it in the OEM codepage and
rem mangles non-ASCII comments.
setlocal
chcp 65001 >nul
set "PS_EXE=powershell"
where pwsh >nul 2>nul && set "PS_EXE=pwsh"
"%PS_EXE%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0md2office.ps1" %*
exit /b %ERRORLEVEL%
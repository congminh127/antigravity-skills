@echo off
rem Double-click to start the Antigravity custom theme daemon (current session only).
cd /d "%~dp0"
set "PATH=%ProgramFiles%\nodejs;%PATH%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install-win.ps1" -NoStartup
pause

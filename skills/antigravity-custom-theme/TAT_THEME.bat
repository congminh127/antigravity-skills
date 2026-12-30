@echo off
rem Double-click to stop the theme and restore Antigravity's default look.
cd /d "%~dp0"
"%ProgramFiles%\nodejs\node.exe" "%~dp0scripts\uninstall.js"
pause

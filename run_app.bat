@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title AbilityBridge AI
if not exist ".venv\Scripts\python.exe" (
    echo Run setup_windows.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" main.py %*
if errorlevel 1 (
    pause
    exit /b 1
)

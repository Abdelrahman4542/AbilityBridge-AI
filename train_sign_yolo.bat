@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title AbilityBridge AI - ArSL 2022 Training
if not exist ".venv\Scripts\python.exe" (
    echo Run setup_windows.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" train_sign_yolo.py %*
if errorlevel 1 (
    pause
    exit /b 1
)
pause

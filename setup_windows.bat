@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title AbilityBridge AI - Setup
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "LOG=%~dp0setup_log.txt"

if exist "%VENV_PY%" goto :install
where py.exe >nul 2>nul
if not errorlevel 1 (
    py.exe -3.12 -m venv "%~dp0.venv" >"%LOG%" 2>&1
    if not errorlevel 1 goto :install
)
for %%P in ("%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%ProgramFiles%\Python312\python.exe" "%USERPROFILE%\python.exe" "python.exe") do (
    "%%~P" -c "import sys, struct; sys.exit(not (sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8))" >nul 2>nul
    if not errorlevel 1 (
        "%%~P" -m venv "%~dp0.venv" >"%LOG%" 2>&1
        if not errorlevel 1 goto :install
    )
)
echo Python 3.12 x64 was not found or the virtual environment could not be created.
goto :failed

:install
"%VENV_PY%" -c "import sys, struct; sys.exit(not (sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8))"
if errorlevel 1 (
    echo The existing .venv needs Python 3.12 x64. Move it aside and run setup again.
    goto :failed
)
"%VENV_PY%" -m pip --version >"%LOG%" 2>&1
if errorlevel 1 (
    "%VENV_PY%" -m ensurepip --default-pip >>"%LOG%" 2>&1
    if errorlevel 1 goto :failed
)
echo Installing application dependencies. This can take several minutes.
"%VENV_PY%" -m pip install -r requirements.txt >>"%LOG%" 2>&1
if errorlevel 1 goto :failed
"%VENV_PY%" scripts\check_project.py --core-only >>"%LOG%" 2>&1
if errorlevel 1 goto :failed
echo Setup complete. Run run_app.bat to open AbilityBridge.
pause
exit /b 0

:failed
echo Setup failed. See setup_log.txt for details.
pause
exit /b 1

@echo off
title AXIS - Touchless Gesture Interface
cd /d "%~dp0"
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"
"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found. Create .venv using the PowerShell setup in README.md.
    pause
    exit /b 1
)
echo Starting AXIS application...
"%PYTHON_EXE%" "%~dp0main.py"
if errorlevel 1 (
    echo [ERROR] AXIS exited with an error. No packages were installed automatically.
    pause
    exit /b 1
)
pause

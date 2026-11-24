@echo off
title AXIS - Participant Experiment & User Study Suite
cd /d "%~dp0"
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"
"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python was not found. Create .venv using the PowerShell setup in README.md.
    pause
    exit /b 1
)
"%PYTHON_EXE%" -m evaluation.experiment_logger
if errorlevel 1 echo Study launcher failed. No packages were installed automatically.
pause

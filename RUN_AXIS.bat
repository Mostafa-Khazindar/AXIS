@echo off
title AXIS - Touchless Gesture Interface
cd /d "%~dp0"

echo ============================================================
echo           AXIS - TOUCHLESS GESTURE INTERFACE
echo ============================================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not added to your system PATH.
    echo Please download and install Python 3.10 or 3.11 from:
    echo   https://www.python.org/downloads/
    echo.
    echo Make sure to check the box: "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo Starting AXIS application...
python main.py

if %errorlevel% neq 0 (
    echo.
    echo [NOTICE] Launch failed. Checking and installing required packages...
    pip install -r requirements.txt
    echo Retrying launch...
    python main.py
)

pause

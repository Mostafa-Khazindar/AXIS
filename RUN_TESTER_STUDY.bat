@echo off
title AXIS - Participant Experiment & User Study Suite
cd /d "%~dp0"

echo ============================================================
echo       AXIS - PARTICIPANT & TESTER EXPERIMENT SUITE
echo ============================================================
echo.
echo Launching the User Study recording interface...
echo.

python -m evaluation.experiment_logger

if %errorlevel% neq 0 (
    echo.
    echo [NOTICE] Installing requirements...
    pip install -r requirements.txt
    python -m evaluation.experiment_logger
)

pause

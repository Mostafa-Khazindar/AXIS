@echo off
setlocal

cd /d "%~dp0"

set "PYTHON_EXE=%USERPROFILE%\axis-venv\Scripts\python.exe"

if not exist "%PYTHON_EXE%" (
    echo ERROR: AXIS Python environment was not found:
    echo %PYTHON_EXE%
    echo.
    pause
    exit /b 1
)

"%PYTHON_EXE%" "%~dp0main.py"

if errorlevel 1 (
    ech o.
    echo ERROR: AXIS exited with an error.
    pause
)

endlocal

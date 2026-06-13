@echo off
title AV Control System
echo ========================================
echo   AV Control System — Starting...
echo ========================================
echo.

cd /d "%~dp0"

:: Check for Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH.
    echo Please install Python 3.8+ from https://python.org
    echo.
    pause
    exit /b 1
)

:: Install dependencies if needed
echo Checking dependencies...
python -c "import fastapi" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing required packages...
    python -m pip install fastapi uvicorn pydantic wmi pywin32 -q
)

:: Start server
echo.
echo Starting AV Control Server...
echo.

python server.py --port 8000

echo.
echo Server stopped.
pause

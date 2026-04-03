@echo off

REM Check if Python is available
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Python is not installed or not in PATH
    exit /b 1
)

REM Create .env file from example if it doesn't exist
if not exist .env (
    copy .env.example .env >nul
    echo Created .env file
)

REM Install dependencies if needed
python -m pip install -q -r requirements.txt 2>nul

REM Run the main CLI entry point
python -m src.main %*

exit /b %errorlevel%
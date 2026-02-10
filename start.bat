@echo off
:: Gaussian Channel Trader - Windows Startup Script
:: This script starts both backend and frontend

echo ==================================================
echo    Gaussian Channel Trader - Starting Up
echo ==================================================
echo.

:: Check if Python is available
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ERROR: Python is not installed. Please install Python 3.10+
    pause
    exit /b 1
)

:: Check if Node is available
where node >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ERROR: Node.js is not installed. Please install Node 18+
    pause
    exit /b 1
)

:: Setup backend
echo Setting up backend...
cd backend

:: Create virtual environment if it doesn't exist
if not exist "venv" (
    echo Creating Python virtual environment...
    python -m venv venv
)

:: Activate virtual environment and install dependencies
call venv\Scripts\activate.bat
echo Installing Python dependencies...
pip install -r requirements.txt -q

:: Start backend in new window
echo Starting backend server on http://localhost:8000
start "Gaussian Trader - Backend" cmd /k "venv\Scripts\activate.bat && python main.py"

:: Wait for backend
timeout /t 3 /nobreak >nul

:: Setup frontend
echo Setting up frontend...
cd ..\frontend

:: Install dependencies if node_modules doesn't exist
if not exist "node_modules" (
    echo Installing Node dependencies...
    call npm install
)

:: Start frontend in new window
echo Starting frontend on http://localhost:3000
start "Gaussian Trader - Frontend" cmd /k "npm run dev"

echo.
echo ==================================================
echo    Both services are starting!
echo    Backend:  http://localhost:8000
echo    Frontend: http://localhost:3000
echo    API Docs: http://localhost:8000/docs
echo ==================================================
echo.
echo Close the terminal windows to stop the services.
echo.

pause

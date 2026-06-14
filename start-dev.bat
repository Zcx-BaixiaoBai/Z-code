@echo off
chcp 65001 >nul 2>&1
echo.
echo  ╔══════════════════════════════════════╗
echo  ║         Z-code Enterprise            ║
echo  ║    Development Environment Setup     ║
echo  ╚══════════════════════════════════════╝
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

REM Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js not found. Please install Node.js 18+
    pause
    exit /b 1
)

REM Install backend dependencies
echo [1/4] Installing backend dependencies...
cd backend
pip install -r requirements.txt -q 2>nul
if errorlevel 1 (
    echo [WARN] pip install had issues, trying with --user flag...
    pip install -r requirements.txt --user -q
)
cd ..

REM Install frontend dependencies
echo [2/4] Installing frontend dependencies...
cd frontend
call npm install
if errorlevel 1 (
    echo [ERROR] npm install failed. Please check your network connection.
    pause
    exit /b 1
)
cd ..

REM Create workspace directory
if not exist backend\workspace mkdir backend\workspace

REM Start backend in new window
echo [3/4] Starting backend server on port 8000...
start "Z-code Backend" cmd /c "cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

REM Wait for backend to initialize
timeout /t 3 /nobreak >nul

REM Start frontend in new window
echo [4/4] Starting frontend dev server on port 3000...
start "Z-code Frontend" cmd /c "cd frontend && npm run dev"

echo.
echo  ========================================
echo   Z-code Enterprise is starting up!
echo  ========================================
echo.
echo   Frontend:  http://localhost:3000
echo   Backend:   http://localhost:8000
echo   API Docs:  http://localhost:8000/docs
echo.
echo   Default admin: register at /api/v1/auth/register
echo   then login at http://localhost:3000
echo.
echo  ========================================
echo.
pause

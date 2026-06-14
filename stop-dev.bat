@echo off
chcp 65001 >nul 2>&1
echo Stopping Z-code dev servers...

REM Stop the backend (uvicorn listening on :8000)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
  echo Stopping backend (pid %%a)
  taskkill /F /PID %%a >nul 2>&1
)

REM Stop the frontend (vite listening on :3000)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :3000 ^| findstr LISTENING') do (
  echo Stopping frontend (pid %%a)
  taskkill /F /PID %%a >nul 2>&1
)

echo Done.

@echo off
chcp 65001 >nul 2>&1
echo.
echo  ==========================================
echo   Z-code Enterprise - Docker Deployment
echo  ==========================================
echo.

docker --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker not found. Please install Docker Desktop first.
    echo Install guide: https://docs.docker.com/desktop/install/windows/
    exit /b 1
)

docker-compose --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Compose not found. Please install it first.
    exit /b 1
)

if not exist .env (
    echo [INFO] Creating .env from template...
    copy .env.example .env
    echo [WARN] Please edit .env to set SECRET_KEY and other sensitive values.
)

echo [INFO] Creating data directories...
if not exist uploads mkdir uploads
if not exist logs mkdir logs

echo [INFO] Building Docker images...
docker-compose build

echo [INFO] Starting services...
docker-compose up -d

echo [INFO] Waiting for services to start...
timeout /t 10 /nobreak >nul

echo [INFO] Checking service status...
docker-compose ps

echo.
echo  ==========================================
echo   Deployment Complete!
echo  ==========================================
echo.
echo   Frontend:  http://localhost:3000
echo   Backend:   http://localhost:8000
echo   API Docs:  http://localhost:8000/docs
echo.
echo   Default admin credentials:
echo     Username: admin
echo     Password: admin123
echo.
echo   Common commands:
echo     View logs:   docker-compose logs -f
echo     Stop:        docker-compose down
echo     Restart:     docker-compose restart
echo.
echo  [IMPORTANT] Change the default password in production!
echo.
pause

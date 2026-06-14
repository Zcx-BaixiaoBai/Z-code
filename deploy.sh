#!/bin/bash
# Z-code Enterprise - Docker Deployment Script

set -e

echo ""
echo "=========================================="
echo "  Z-code Enterprise - Docker Deployment"
echo "=========================================="
echo ""

if ! command -v docker &> /dev/null; then
    echo "[ERROR] Docker not found. Please install Docker first."
    echo "Install guide: https://docs.docker.com/get-docker/"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "[ERROR] Docker Compose not found. Please install it first."
    exit 1
fi

if [ ! -f .env ]; then
    echo "[INFO] Creating .env from template..."
    cp .env.example .env
    echo "[WARN] Please edit .env to set SECRET_KEY and other sensitive values."
fi

echo "[INFO] Creating data directories..."
mkdir -p uploads logs

echo "[INFO] Building Docker images..."
docker-compose build

echo "[INFO] Starting services..."
docker-compose up -d

echo "[INFO] Waiting for services to start..."
sleep 10

echo "[INFO] Checking service status..."
docker-compose ps

echo ""
echo "=========================================="
echo "  Deployment Complete!"
echo "=========================================="
echo ""
echo "  Frontend:  http://localhost:3000"
echo "  Backend:   http://localhost:8000"
echo "  API Docs:  http://localhost:8000/docs"
echo ""
echo "  Default admin credentials:"
echo "    Username: admin"
echo "    Password: admin123"
echo ""
echo "  Common commands:"
echo "    View logs:   docker-compose logs -f"
echo "    Stop:        docker-compose down"
echo "    Restart:     docker-compose restart"
echo "    Enter backend: docker-compose exec backend sh"
echo ""
echo "  [IMPORTANT] Change the default password in production!"
echo ""

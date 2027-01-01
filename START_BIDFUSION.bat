@echo off
chcp 65001 >nul
setlocal
cd /d E:\BidFusion-AI

echo ========================================================
echo   BidFusion AI (Drive E Package - Gemini Embedding)
echo ========================================================

where docker >nul 2>nul
if errorlevel 1 (
  if exist "C:\Program Files\Docker\Docker\resources\bin\docker.exe" (
    set "PATH=%PATH%;C:\Program Files\Docker\Docker\resources\bin"
  ) else (
    echo [LOI] Chua cai Docker Desktop. Cai bang: winget install Docker.DockerDesktop
    pause
    exit /b 1
  )
)

where uv >nul 2>nul
if errorlevel 1 (
  echo [INFO] Chua co uv, dang cai uv...
  pip install uv
)

if not exist ".env" (
  echo [LOI] Thieu file E:\BidFusion-AI\.env
  pause
  exit /b 1
)

echo [1/5] Khoi dong Postgres, Qdrant, Redis, MinIO (data o E:\BidFusion-AI\docker-data)...
docker compose -f docker-compose.full.yml up -d
if errorlevel 1 (
  echo [LOI] Khong khoi dong duoc Docker containers. Hay mo Docker Desktop truoc.
  pause
  exit /b 1
)

echo [2/5] Cho Postgres san sang (5 giay)...
timeout /t 5 /nobreak >nul

echo [3/5] Cai dependencies backend ^& migrate DB...
cd /d E:\BidFusion-AI\backend
set UV_CACHE_DIR=E:\BidFusion-AI\.cache\uv
call uv sync
if errorlevel 1 (
  echo [LOI] uv sync that bai.
  pause
  exit /b 1
)
call uv run alembic upgrade head
if errorlevel 1 (
  echo [LOI] alembic upgrade head that bai.
  pause
  exit /b 1
)

if not exist "E:\BidFusion-AI\.seeded" (
  echo [INFO] Lan dau chay: seed du lieu demo...
  call uv run python -m app.scripts.seed_admin
  call uv run python -m app.scripts.seed_demo
  call uv run python -m app.scripts.seed_ai_tasks
  call uv run python -m app.scripts.seed_pdfs
  echo done > E:\BidFusion-AI\.seeded
)

echo [4/5] Kiem tra node_modules frontend...
cd /d E:\BidFusion-AI\frontend
set npm_config_cache=E:\BidFusion-AI\.cache\npm
if not exist "node_modules" (
  call npm install
)

echo [5/5] Mo Backend (:8000) va Frontend (:3000)...
start "BidFusion Backend (:8000)" cmd /k "cd /d E:\BidFusion-AI\backend && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
start "BidFusion Frontend (:3000)" cmd /k "cd /d E:\BidFusion-AI\frontend && npm run dev"

echo.
echo [OK] Dang chay tai:
echo      Frontend: http://localhost:3000
echo      Backend : http://localhost:8000/docs
echo.
pause

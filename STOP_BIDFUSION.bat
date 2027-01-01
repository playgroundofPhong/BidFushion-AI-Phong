@echo off
chcp 65001 >nul
cd /d E:\BidFusion-AI
echo Dang dung cac container BidFusion AI...
docker compose -f docker-compose.full.yml down
echo [OK] Da dung.
pause

@echo off
chcp 65001 >nul
title Classy - Server
cd /d %~dp0
echo Dang khoi dong Classy tai http://localhost:8000 ...
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
pause

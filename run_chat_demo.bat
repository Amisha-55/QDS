@echo off
title QDS Web Chat - DEMO MODE
set QDS_CHAT_DEMO=1
cd /d "%~dp0"
echo ========================================================
echo   QDS Web Chat - DEMO MODE (attacks allowed, do not deploy)
echo   Open http://localhost:8000/chat/ in your browser
echo   Attack it from a second terminal in this folder:
echo     python -m attack_console --web-chat
echo   Keep this window open while chatting
echo ========================================================
echo.
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000
pause

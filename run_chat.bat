@echo off
title QDS Web Chat
cd /d "%~dp0"
echo ========================================================
echo   QDS Web Chat
echo   Open http://localhost:8000/chat/ in your browser
echo   Friends on the same Wi-Fi join with your invite link
echo   Keep this window open while chatting
echo ========================================================
echo.
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000
pause

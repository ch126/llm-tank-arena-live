@echo off
chcp 65001 > nul
cd /d "%~dp0"
if not exist "node_modules\ws" (
  echo [Arena] Installing dependencies...
  call npm install
)
echo.
echo [Arena] Starting Co-Creator Live Arena Server on http://localhost:3100 ...
echo [Arena] Need public invite link for remote co-creators? Run in another terminal:
echo         cloudflared tunnel --url http://localhost:3100
echo.
node server\index.js
pause

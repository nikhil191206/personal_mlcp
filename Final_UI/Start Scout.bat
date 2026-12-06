@echo off
rem Double-click to start the Market & Technology Scout. Close this window to stop it.
cd /d "%~dp0"
title Market and Technology Scout
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js is not installed. Please install it from https://nodejs.org and double-click this file again.
  pause
  exit /b 1
)
if not exist node_modules (
  echo First start: installing the site. This takes a minute...
  call npm install
)
echo Starting the Scout. Your browser opens in a few seconds.
start "" /b cmd /c "timeout /t 6 /nobreak >nul & start http://127.0.0.1:5180"
call npm run dev
pause

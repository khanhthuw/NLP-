@echo off
setlocal
cd /d "%~dp0frontend"

if not exist "package.json" (
  echo ERROR: frontend\package.json not found.
  exit /b 1
)

npm run dev

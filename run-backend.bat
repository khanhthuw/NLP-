@echo off
setlocal
cd /d "%~dp0"

if not exist "venv\Scripts\activate.bat" (
  echo ERROR: venv not found. Run setup.bat first.
  exit /b 1
)

call "venv\Scripts\activate.bat"
if errorlevel 1 (
  echo ERROR: Cannot activate virtual environment.
  exit /b 1
)

uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

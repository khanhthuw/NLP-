@echo off
setlocal
cd /d "%~dp0"

if not exist ".env" (
  if exist ".env.example" (
    copy /Y ".env.example" ".env" >nul
    echo Created .env from .env.example
  ) else (
    echo WARNING: .env.example not found. Create .env manually.
  )
)

if not exist "venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  python -m venv venv
  if errorlevel 1 (
    echo ERROR: Cannot create virtual environment. Check Python 3.10+ installation.
    exit /b 1
  )
)

call "venv\Scripts\activate.bat"
if errorlevel 1 (
  echo ERROR: Cannot activate virtual environment.
  exit /b 1
)

echo Installing backend dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo ERROR: Failed to install Python dependencies.
  exit /b 1
)

if exist "frontend\package.json" (
  echo Installing frontend dependencies...
  pushd "frontend"
  npm install
  if errorlevel 1 (
    popd
    echo ERROR: Failed to install frontend dependencies.
    exit /b 1
  )
  popd
)

echo.
echo Setup completed successfully.
echo Next: run-app.bat (or run-backend.bat and run-frontend.bat separately).
exit /b 0

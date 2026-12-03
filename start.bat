@echo off
title ASLAM AI STUDIO
cd /d "%~dp0backend"
if not exist .venv\Scripts\python.exe (
  echo First run: installing. This needs internet and takes a few minutes.
  py -3 -m venv .venv || python -m venv .venv
)
if not exist .venv\Scripts\python.exe (
  echo Python was not found. Install Python 3.12 from python.org and tick "Add to PATH".
  pause
  exit /b 1
)
.venv\Scripts\python -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo Installation failed. Check your internet and run start.bat again.
  pause
  exit /b 1
)
echo.
echo Open http://127.0.0.1:8000 in your browser. Keep this window open.
start "" /b cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000"
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause

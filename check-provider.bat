@echo off
cd /d "%~dp0backend"
.venv\Scripts\python check_provider.py
pause

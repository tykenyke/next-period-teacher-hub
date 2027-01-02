@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment not found. See teacher_hub\public_site\README.md
  pause
  exit /b 1
)
echo Next Period - Live NEIS connector
echo Leave this window open while in use. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -u teacher_hub\public_site\neis_link.py
if errorlevel 1 pause

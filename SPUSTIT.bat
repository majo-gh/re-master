@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Nejdrive spustte INSTALOVAT.bat
  pause
  exit /b
)
start "" ".venv\Scripts\pythonw.exe" app.py

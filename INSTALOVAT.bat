@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Re-Master - instalace

py -3.11 -c "import sys" >nul 2>&1
if errorlevel 1 (
  echo Python 3.11 nebyl nalezen, instaluji ho pres winget...
  winget install -e --id Python.Python.3.11 --accept-package-agreements --accept-source-agreements
  echo.
  echo Python je nainstalovany. Zavrete toto okno a spustte INSTALOVAT.bat znovu.
  pause
  exit /b
)

if not exist ".venv\Scripts\python.exe" (
  echo Vytvarim prostredi...
  py -3.11 -m venv .venv
)
echo Instaluji knihovny (poprve to muze trvat nekolik minut)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Instalace knihoven selhala.
  pause
  exit /b 1
)

echo.
echo Hotovo. Aplikaci spoustejte souborem SPUSTIT.bat
start "" ".venv\Scripts\pythonw.exe" app.py
timeout /t 3 >nul

@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Nejdrive spustte INSTALOVAT.bat
  pause
  exit /b
)
".venv\Scripts\python.exe" -m pip install pyinstaller
".venv\Scripts\pyinstaller.exe" --noconfirm --windowed --name ReMaster --icon packaging\remaster.ico --add-data "packaging\remaster.ico;." --collect-all matchering --collect-all pyaudiowpatch --collect-all soxr --collect-data pyloudnorm --collect-submodules comtypes app.py
xcopy /E /I /Y notification dist\ReMaster\notification >nul
echo.
echo Hotovo: dist\ReMaster\ReMaster.exe  (celou slozku dist\ReMaster lze presunout kamkoli)
pause

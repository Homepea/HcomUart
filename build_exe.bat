@echo off
setlocal
cd /d "%~dp0"

rem This machine has PyQt5/PyQt6/PySide6 installed; force the binding the app uses.
set QT_API=pyqt6

echo Building HcomUart...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --onefile ^
  --name HcomUart ^
  --icon icon.ico ^
  --add-data "icon.ico;." ^
  --add-data "wave_protocol_demo.c;." ^
  main.py

if errorlevel 1 (
  echo.
  echo Build failed.
  pause
  exit /b 1
)

echo.
echo Build OK:
echo %cd%\dist\HcomUart.exe
pause

@echo off
cd /d "%~dp0"
if not exist ".runtime\venv\Scripts\pythonw.exe" (
  echo Please run setup.ps1 first.
  pause
  exit /b 1
)
start "" ".runtime\venv\Scripts\pythonw.exe" "%~dp0studio.py"

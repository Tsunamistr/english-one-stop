@echo off
setlocal
set "ROOT=%~dp0"
set "PYW=%ROOT%.venv\Scripts\pythonw.exe"
if not exist "%PYW%" (
  echo Python environment not found. Run setup.ps1 first.
  pause
  exit /b 1
)
start "" "%PYW%" "%ROOT%run_app.py"
exit /b 0

@echo off
setlocal
cd /d "%~dp0"
if not exist "..\flash-src\.venv\flashcua-installed-v2" (
  py -3.12 -X utf8 setup.py
  if errorlevel 1 goto fail
)
"..\flash-src\.venv\Scripts\python.exe" -X utf8 launcher.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
pause
exit /b 1
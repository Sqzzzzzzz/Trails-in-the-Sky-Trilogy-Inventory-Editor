@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-dev.txt || exit /b 1
".venv\Scripts\python.exe" scripts\build.py
exit /b %errorlevel%


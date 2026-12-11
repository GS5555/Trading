@echo off
title Algo Command Center - Setup
cd /d "%~dp0"
echo.
echo  === Checking Python ===
set PY=
where py >nul 2>&1 && set PY=py -3
if not defined PY ( where python >nul 2>&1 && set PY=python )
if not defined PY (
  echo  Python 3.10 or newer is not installed.
  echo  Download it from https://www.python.org/downloads/ and tick "Add Python to PATH" during install.
  pause & exit /b 1
)
%PY% --version
if not exist .venv (
  echo  Creating private Python environment ...
  %PY% -m venv .venv || ( echo Failed to create environment & pause & exit /b 1 )
)
echo  === Installing / checking required packages ===
call .venv\Scripts\python.exe -m pip install --upgrade pip -q
call .venv\Scripts\python.exe -m pip install -r requirements.txt -q || ( echo Package install failed. Check your internet and run setup.bat again. & pause & exit /b 1 )
if not exist .env copy .env.example .env >nul
echo.
echo  All set. Settings file: .env  (MODE=DEMO is on by default)
echo  Now double-click start.bat
pause

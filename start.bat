@echo off
title Algo Command Center
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe ( echo First run: setting things up ... & call setup.bat )
if not exist .env copy .env.example .env >nul
rem ---- load .env into this window ----
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%b"
echo  Starting Algo Command Center  (mode: %MODE%)
echo  Leave this window open. Your browser opens by itself.
echo  To stop: close this window, or double-click stop.bat
call .venv\Scripts\python.exe run.py
echo.
echo  Program ended.
pause

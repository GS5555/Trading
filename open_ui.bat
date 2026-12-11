@echo off
cd /d "%~dp0"
set PORT=8000
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do if /i "%%a"=="PORT" set "PORT=%%b"
start http://localhost:%PORT%

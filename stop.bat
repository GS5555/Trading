@echo off
cd /d "%~dp0"
set PORT=8000
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do if /i "%%a"=="PORT" set "PORT=%%b"
echo  Stopping Algo Command Center on port %PORT% ...
powershell -NoProfile -Command "try { Invoke-RestMethod -Method Post http://localhost:%PORT%/api/system/stop | Out-Null; Write-Host stopped } catch { Write-Host not running }"
timeout /t 2 >nul

@echo off
cd /d "%~dp0"
echo  Creating backup (settings, journal, data vault) ...
powershell -NoProfile -ExecutionPolicy Bypass -File backup.ps1
pause

@echo off
cd /d "%~dp0"
echo  This makes Algo Command Center (and all AI agents) start by themselves.
echo   1 = when you log in to Windows (no admin needed)
echo   2 = when the PC boots, even before login (run this file as Administrator)
set /p C=Choose 1 or 2: 
if "%C%"=="2" ( schtasks /Create /F /SC ONSTART /RU SYSTEM /TN "AlgoCommandCenter" /TR "wscript.exe \"%~dp0start_hidden.vbs\"" ) else ( schtasks /Create /F /SC ONLOGON /TN "AlgoCommandCenter" /TR "wscript.exe \"%~dp0start_hidden.vbs\"" )
echo.
echo  Done. Check with: schtasks /Query /TN AlgoCommandCenter
echo  Open the app any time at http://localhost:8000
pause

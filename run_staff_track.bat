@echo off
setlocal
title STAFF_TRACK SYSTEM

cd /d "%~dp0"

set "PYTHON=%~dp0venv\Scripts\python.exe"
set "APP=%~dp0backend\app.py"

echo ========================================
echo          STAFF_TRACK SYSTEM
echo ========================================
echo.

if not exist "%PYTHON%" (
    echo ERROR: Cannot find Python:
    echo %PYTHON%
    pause
    exit /b 1
)

if not exist "%APP%" (
    echo ERROR: Cannot find Flask app:
    echo %APP%
    pause
    exit /b 1
)

echo Starting Flask...

start "STAFF_TRACK SERVER" /D "%~dp0" "%PYTHON%" "%APP%"

echo Waiting for server...

powershell -NoProfile -Command "$ready=$false; for($i=0;$i -lt 30;$i++){try{$r=Invoke-WebRequest 'http://127.0.0.1:5000/api/health' -UseBasicParsing -TimeoutSec 1; if($r.StatusCode -eq 200){$ready=$true;break}}catch{}; Start-Sleep -Seconds 1}; if(-not $ready){exit 1}"

if errorlevel 1 (
    echo ERROR: Flask did not become ready.
    echo Check the STAFF_TRACK SERVER window.
    pause
    exit /b 1
)

echo.
echo STAFF_TRACK IS RUNNING!
start "" "http://127.0.0.1:5000/dashboard"
exit

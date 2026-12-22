
@echo off
setlocal
title STAFF_TRACK SYSTEM
color 0A

REM ==========================================
REM STAFF_TRACK CONFIGURATION
REM ==========================================

set "PROJECT=C:\Users\Sadat\Desktop\Staff_Track"
set "PYTHON=%PROJECT%\venv\Scripts\python.exe"
set "APP=%PROJECT%\backend\app.py"

echo ========================================
echo          STAFF_TRACK SYSTEM
echo ========================================
echo.

REM ==========================================
REM CHECK PYTHON
REM ==========================================

echo Checking Python environment...

if not exist "%PYTHON%" (
    echo.
    echo ERROR: Python executable not found.
    echo Location: %PYTHON%
    pause
    exit /b 1
)

echo Python environment FOUND.

REM ==========================================
REM CHECK FLASK APPLICATION
REM ==========================================

if not exist "%APP%" (
    echo ERROR: Flask application not found.
    pause
    exit /b 1
)

echo Flask application FOUND.
echo.

REM ==========================================
REM START FLASK
REM ==========================================

echo Starting STAFF_TRACK server...

start "STAFF_TRACK SERVER" /D "%PROJECT%" "%PYTHON%" "%APP%"

REM ==========================================
REM WAIT FOR SERVER
REM ==========================================

echo Waiting for server to become ready...

powershell -NoProfile -Command "$ready=$false; for($i=0;$i -lt 30;$i++){try{$r=Invoke-WebRequest 'http://127.0.0.1:5000/api/health' -UseBasicParsing -TimeoutSec 1; if($r.StatusCode -eq 200){$ready=$true;break}}catch{}; Start-Sleep -Seconds 1}; if(-not $ready){exit 1}"

if errorlevel 1 (
    echo.
    echo ERROR: Flask server failed to start.
    echo Check the STAFF_TRACK SERVER window.
    pause
    exit /b 1
)

REM ==========================================
REM OPEN DASHBOARD
REM ==========================================

echo.
echo ========================================
echo       STAFF_TRACK IS READY!
echo ========================================

start "" "http://127.0.0.1:5000/dashboard"

exit

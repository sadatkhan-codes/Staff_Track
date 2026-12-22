@echo off
title STOP STAFF_TRACK

echo ========================================
echo          STOP STAFF_TRACK
echo ========================================
echo.

powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process | Where-Object {$_.Name -eq 'python.exe' -and $_.CommandLine -like '*backend\app.py*'}; if($p){$p | ForEach-Object {Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}; Write-Host 'STAFF_TRACK stopped.'}else{Write-Host 'STAFF_TRACK is not running.'}"

echo.
pause

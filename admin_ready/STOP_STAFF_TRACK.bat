
@echo off
title STOP STAFF_TRACK
color 0C

echo ========================================
echo        STOPPING STAFF_TRACK
echo ========================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue; if ($p) { $ids = $p | Select-Object -ExpandProperty OwningProcess -Unique; foreach ($id in $ids) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }; Write-Host 'STAFF_TRACK server stopped.' } else { Write-Host 'STAFF_TRACK server is not running.' }"

echo.
pause

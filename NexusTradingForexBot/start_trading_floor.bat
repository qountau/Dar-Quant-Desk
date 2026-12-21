@echo off
rem Double-click launcher for the Trading Floor (Windows).
rem Delegates to start_trading_floor.ps1 with execution-policy bypass.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_trading_floor.ps1"
pause

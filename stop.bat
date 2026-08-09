@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title Grok Register Panel - Stop

echo ========================================
echo   Stop Grok Register Panel processes
echo ========================================
echo.

set "MONITOR_PORT=8787"
if exist ".env.monitor" (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env.monitor") do (
    if /i "%%~A"=="MONITOR_PORT" set "MONITOR_PORT=%%~B"
  )
)

echo [1] Kill process listening on port %MONITOR_PORT% ...
for /f "tokens=5" %%P in ('netstat -ano 2^>nul ^| findstr /R /C:":%MONITOR_PORT% .*LISTENING"') do (
  echo     taskkill PID %%P
  taskkill /PID %%P /F >nul 2>&1
)

echo [2] Kill Grok-Register windows ...
taskkill /FI "WINDOWTITLE eq Grok-Register-Monitor*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Grok-Register-GUI*" /F >nul 2>&1

echo [3] Kill python from this project folder ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$root=(Resolve-Path -LiteralPath '%CD%').Path; Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'python' -and $_.CommandLine -and ($_.CommandLine -like ('*'+$root+'*')) } | ForEach-Object { Write-Host ('    stop PID '+[string]$_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

echo.
echo Done.
echo.
pause
endlocal

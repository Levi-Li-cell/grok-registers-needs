@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title Grok Register Panel - Start

echo ========================================
echo   Grok Register Panel - One Click Start
echo ========================================
echo.

set "MONITOR_TOKEN=admin123"
set "MONITOR_HOST=127.0.0.1"
set "MONITOR_PORT=8787"
set "PANEL_INCLUDE_TAIL=0"
set "PYTHONUNBUFFERED=1"
set "PYTHONIOENCODING=utf-8"
set "CPA_AUTH_DIR=%CD%\cpa_auth"
set "CURL_CA_BUNDLE=C:\certs\cacert.pem"

if exist ".env.monitor" (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env.monitor") do (
    if /i "%%~A"=="MONITOR_TOKEN" set "MONITOR_TOKEN=%%~B"
    if /i "%%~A"=="MONITOR_HOST" set "MONITOR_HOST=%%~B"
    if /i "%%~A"=="MONITOR_PORT" set "MONITOR_PORT=%%~B"
    if /i "%%~A"=="PANEL_INCLUDE_TAIL" set "PANEL_INCLUDE_TAIL=%%~B"
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Missing .venv\Scripts\python.exe
  echo.
  echo Run these once in this folder:
  echo   python -m venv .venv
  echo   .venv\Scripts\activate
  echo   pip install -r requirements.txt
  echo   python -m camoufox fetch
  echo.
  pause
  exit /b 1
)

if not exist "webui\monitor.py" (
  echo [ERROR] Missing webui\monitor.py
  pause
  exit /b 1
)

if not exist "config.json" (
  if exist "config.example.json" (
    echo [INFO] Creating config.json from config.example.json
    copy /Y "config.example.json" "config.json" >nul
  ) else (
    echo [WARN] No config.json found. Configure email and proxy first.
  )
)

echo [1/3] Checking old process on port %MONITOR_PORT% ...
for /f "tokens=5" %%P in ('netstat -ano 2^>nul ^| findstr /R /C:":%MONITOR_PORT% .*LISTENING"') do (
  echo       Killing PID %%P
  taskkill /PID %%P /F >nul 2>&1
)
ping -n 2 127.0.0.1 >nul

echo [2/3] Starting Web monitor...
echo       URL:   http://%MONITOR_HOST%:%MONITOR_PORT%/
echo       Token: %MONITOR_TOKEN%
echo.

start "Grok-Register-Monitor" /D "%CD%" ".venv\Scripts\python.exe" -u webui\monitor.py

set /a _wait=0
:wait_port
ping -n 2 127.0.0.1 >nul
set /a _wait+=1
netstat -ano 2>nul | findstr /R /C:":%MONITOR_PORT% .*LISTENING" >nul 2>&1
if not errorlevel 1 goto port_ok
if %_wait% GEQ 15 (
  echo [WARN] Port %MONITOR_PORT% not ready in 15s. Opening browser anyway.
  goto open_browser
)
goto wait_port

:port_ok
echo [3/3] Panel is ready.

:open_browser
start "" "http://%MONITOR_HOST%:%MONITOR_PORT%/"

echo.
echo ----------------------------------------
echo  Browser opened.
echo  Login token: %MONITOR_TOKEN%
echo.
echo  Closing THIS window does NOT stop the panel.
echo  To stop: run stop.bat
echo  Or close the window titled Grok-Register-Monitor.
echo ----------------------------------------
echo.
pause
endlocal

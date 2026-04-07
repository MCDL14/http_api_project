@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul

set "PYTHON_CMD=python"
if exist ".venv\Scripts\python.exe" (
    set "PYTHON_CMD=.venv\Scripts\python.exe"
)

echo ========================================
echo  DICloak HTTP API Test
echo ========================================

echo.
echo [Run Tests]
%PYTHON_CMD% run_tests.py %*
set TEST_EXIT=%ERRORLEVEL%

echo.
echo [Generate Report]
%PYTHON_CMD% generate_report_v2.py

echo.
echo [Start Report Server]
start "DICloakHttpReportServer" %PYTHON_CMD% serve_report.py

echo.
echo [Feishu Notify]
%PYTHON_CMD% notify_feishu.py

echo.
echo Done! Press any key to stop report server and exit.
echo.
pause >nul
taskkill /FI "WINDOWTITLE eq DICloakHttpReportServer" /F >nul 2>&1
exit /b %TEST_EXIT%

@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if not errorlevel 1 (
  py -3.12 -m venv .venv
  goto check_environment
)
py -3 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if not errorlevel 1 (
  py -3 -m venv .venv
  goto check_environment
)
python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if errorlevel 1 goto missing_python
python -m venv .venv

:check_environment
if errorlevel 1 goto failed
if not exist ".venv\Scripts\python.exe" goto failed

:install
".venv\Scripts\python.exe" -m pip install -r requirements-lock.txt
if errorlevel 1 goto failed
echo.
echo Setup completed. Run Start.cmd to open RoomPlan.
pause
exit /b 0

:missing_python
echo Python 3.11 or later is required. Tested with Python 3.12.
echo Download Python from https://www.python.org/downloads/windows/
echo Enable "Add python.exe to PATH" during installation.
pause
exit /b 1

:failed
echo.
echo Setup failed. Check the error above and your internet connection.
echo Fix the problem and run Setup.cmd again.
pause
exit /b 1

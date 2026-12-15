@echo off
setlocal
REM Builds dist\Mawaqit\Mawaqit.exe  (the CI also wraps it in the installer Mawaqit-Setup-<version>.exe)
REM Works offline when the "wheels" folder is present (packages for Windows 64-bit, Python 3.15 / 3.14).
cd /d "%~dp0"

set "PY="
py -3.15 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3.15"
if not defined PY (
  py -3 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
  python --version >nul 2>&1
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo Python was not found. Please install Python from python.org and run this file again.
  pause
  exit /b 1
)
echo Using: %PY%
%PY% --version
echo.

if exist .venv rmdir /s /q .venv
echo [1/3] Creating virtual environment...
%PY% -m venv .venv || goto :error
call .venv\Scripts\activate.bat

echo [2/3] Installing requirements...
if exist wheels (
  echo Using the offline wheels folder - no internet needed.
  python -m pip install --no-index --find-links=wheels -r requirements.txt || goto :error
) else (
  python -m pip install --default-timeout=120 --retries 10 -r requirements.txt || goto :error
)

echo [3/3] Building the app...
pyinstaller --noconfirm --clean --windowed --name Mawaqit ^
  --icon assets\icon.ico ^
  --add-data "fonts;fonts" --add-data "assets;assets" ^
  main.py || goto :error

echo.
echo Done. Your app is in:  dist\Mawaqit\Mawaqit.exe
echo (Copy the whole dist\Mawaqit folder wherever you like.)
pause
exit /b 0

:error
echo.
echo Something went wrong. Please copy the messages above and send them to Claude.
pause
exit /b 1

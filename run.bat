@echo off
REM Run the widget directly from source (after build.bat has created the .venv folder)
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" main.py
) else (
    start "" pyw main.py
)

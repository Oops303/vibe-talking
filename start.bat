@echo off
rem voice_input: start in background (no window)
start "" "%~dp0..\..\pythonw.exe" "%~dp0run.py" 2>nul
if errorlevel 1 start "" pythonw "%~dp0run.py"

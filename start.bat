@echo off
rem vibe-talking: start in background (no window)
set "ROOT=%~dp0"
where pythonw.exe >nul 2>nul
if errorlevel 1 goto :anaconda
start "" pythonw "%ROOT%run.py"
goto :eof

:anaconda
start "" "C:\ProgramData\anaconda3\pythonw.exe" "%ROOT%run.py"

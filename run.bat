@echo off
REM One-click launcher: no installation needed, the app only uses the Python standard library.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 app.py %*) || (python app.py %*)
pause

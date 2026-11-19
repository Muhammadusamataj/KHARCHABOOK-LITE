@echo off
rem Run KharchaBook from source (developers). End users should use the installer.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)
%PY% -m pip install -q -r requirements.txt
%PY% app.py %*

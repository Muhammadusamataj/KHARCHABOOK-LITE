@echo off
cd /d "%~dp0"
python tailscale_phone.py %*
if errorlevel 9009 py -3 tailscale_phone.py %*
if errorlevel 1 pause

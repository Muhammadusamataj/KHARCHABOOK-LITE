@echo off
rem Builds dist\KharchaBook-Lite-Setup-<version>.exe on Windows 10/11.
rem Usage: BUILD_INSTALLER_WINDOWS.bat            (version from app.py)
rem        BUILD_INSTALLER_WINDOWS.bat 2.6.3      (must match VERSION in app.py)
rem Needs: Python 3.10+ (python.org, "Add to PATH") and NSIS 3 (winget install NSIS.NSIS).
setlocal
set VER=%~1
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)
for /f "delims=" %%V in ('%PY% packaging\check_build_version.py --print') do set APPVER=%%V
if "%VER%"=="" set VER=%APPVER%
%PY% packaging\check_build_version.py %VER% || goto :fail
%PY% packaging\check_disk_space.py . || goto :fail

echo [1/3] Installing build tools...
%PY% -m pip install --upgrade -r requirements.txt -r packaging\requirements-build.txt || goto :fail
echo [2/3] Building KharchaBook.exe (PyInstaller, one-folder)...
%PY% -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging\KharchaBook.spec || goto :fail
echo [3/3] Building installer (NSIS)...
set MAKENSIS=makensis
where makensis >nul 2>nul
if not %errorlevel%==0 (
  if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set MAKENSIS="%ProgramFiles(x86)%\NSIS\makensis.exe"
  if exist "%ProgramFiles%\NSIS\makensis.exe" set MAKENSIS="%ProgramFiles%\NSIS\makensis.exe"
)
%MAKENSIS% /V2 /DVERSION=%VER% packaging\KharchaBook.nsi || goto :fail
echo.
echo Installer ready: dist\KharchaBook-Lite-Setup-%VER%.exe
pause
exit /b 0
:fail
echo.
echo Build failed. See the messages above.
pause
exit /b 1

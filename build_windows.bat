@echo off
rem K-Pg Windows build  ->  dist\K-Pg\K-Pg.exe
rem (ASCII only + CRLF line endings: required by cmd.exe)
cd /d "%~dp0"

rem --- Find a working Python -------------------------------------------
rem To force a version, edit the next line, e.g.:  set PY=py -3.12
set PY=
if defined PY goto check
py -3 --version >nul 2>nul && set PY=py -3
if not defined PY python --version >nul 2>nul && set PY=python
if not defined PY goto nopython

:check
echo Using:
%PY% --version
if errorlevel 1 goto nopython

%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
%PY% -m PyInstaller --noconfirm --windowed --onedir --name K-Pg --icon app.ico --add-data "app.ico;." kpg.py
if errorlevel 1 goto fail

echo.
echo Done: dist\K-Pg\K-Pg.exe
echo For an installer, compile installer\KPg_setup.iss with Inno Setup.
pause
exit /b 0

:nopython
echo.
echo Python was not found. Install Python 3.10-3.13 from https://www.python.org
echo (check "Add python.exe to PATH"), or edit the  set PY=  line in this file.
pause
exit /b 1

:fail
echo.
echo Build failed. Check the messages above.
pause
exit /b 1

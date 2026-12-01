@echo off
rem K-Pg Windows build, single file  ->  dist\K-Pg.exe
rem (ASCII only + CRLF line endings: required by cmd.exe)
cd /d "%~dp0"

set PY=python
where python >nul 2>nul || set PY=py

%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
%PY% -m PyInstaller --noconfirm --windowed --onefile --name K-Pg --icon app.ico --add-data "app.ico;." kpg.py
if errorlevel 1 goto fail

echo.
echo Done: dist\K-Pg.exe  (single file - starts a few seconds slower)
pause
exit /b 0

:fail
echo.
echo Build failed. Check the messages above.
pause
exit /b 1

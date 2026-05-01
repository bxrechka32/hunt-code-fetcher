@echo off
REM Build a single-file Windows executable for the companion app.
REM Run inside this folder: build.bat
setlocal
where pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    python -m pip install pyinstaller || goto :err
)
python -m pip install -r requirements.txt || goto :err
pyinstaller --noconfirm --onefile --windowed --name "HuntCodeFetcher" companion.py || goto :err
echo.
echo Done. Executable at: dist\HuntCodeFetcher.exe
goto :eof
:err
echo Build failed.
exit /b 1

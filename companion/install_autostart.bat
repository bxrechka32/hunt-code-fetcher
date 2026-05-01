@echo off
REM Adds HuntCodeFetcher.exe to the current user's Startup folder via shortcut.
setlocal
set EXE=%~dp0dist\HuntCodeFetcher.exe
if not exist "%EXE%" (
    echo Build the exe first: run build.bat
    exit /b 1
)
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set LNK=%STARTUP%\HuntCodeFetcher.lnk

powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%LNK%'); $s.TargetPath='%EXE%'; $s.WorkingDirectory='%~dp0dist'; $s.Save()"
echo Autostart shortcut created at: %LNK%

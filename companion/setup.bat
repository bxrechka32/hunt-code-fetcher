@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion
title ⚜️ Hunt Code Fetcher - Установка

:: ============================================
:: ПРОВЕРКА ЗАПУСКА ИЗ TEMP
:: ============================================
echo %~dp0 | findstr /i "TEMP" >nul
if %errorlevel% equ 0 (
    echo [ОШИБКА] Распакуй архив в обычную папку!
    echo Например: C:\HuntCodeFetcher
    pause
    exit /b 1
)

:: ============================================
:: ПРОВЕРКА ПРАВ АДМИНА
:: ============================================
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  [ОШИБКА] Запусти от имени Администратора!
    echo  Правый клик по setup.bat ^> Запуск от имени администратора
    echo.
    pause
    exit /b 1
)

:: ============================================
:: РАДУЖНЫЙ ASCII-АРТ
:: ============================================
cls
echo [91m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [93m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [92m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [96m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [94m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [95m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo.
echo [91m __   __              __            __   ___      ___        __  ___          __         .__                  [0m
echo [91m/  \ /  \  __ __     /  \          /  \  \  \    /  /  ____ ^|__^| \  \        ^|__^|  ____  ^|  ^|__  ___________ [0m
echo [93m\  v  /  ^|  ^|  \   /  v  \   ___  /  v  \  \  \/\/  / _/ ___\^|  ^|  \  \        __  / ___\ ^|  ^|  \/  _ \_  __ \ [0m
echo [92m \   /   ^|  ^|  /  /   _   \ / _ \/   _   \  \      /  \  \___^|  ^|  /   \      / / \  \___^|   Y  \  ___/^|  ^| \/ [0m
echo [96m  \_/    ^|____/  /___/ \___\\___/___/ \___\  \_/\_/    \___  ^>__^| /___/\____/ /_/  \___  ^>___^|  /\___  ^>__^|    [0m
echo [94m                                                            \/          \_____\/          \/     \/     \/        [0m
echo.
echo [95m  ⚜️  Hunt Lobby Code Fetcher v2.0 - Установка  ⚜️  [0m
echo [95m  ────────────────────────────────────────────  [0m
echo.
echo  [96mВсё установится автоматически. Ничего нажимать не нужно.[0m
echo.

:: ============================================
:: ПРОВЕРКА / УСТАНОВКА PYTHON
:: ============================================
echo [96m[1/5] Python...[0m
set "PYTHON="
where python >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('where python') do set "PYTHON=%%i"
    for /f "tokens=2" %%i in ('python --version 2^>^&1') do set "PYVER=%%i"
    echo [92m[OK] Python %PYVER%[0m
) else (
    echo [93m[!] Устанавливаю Python 3.12...[0m
    winget install Python.Python.3.12 --silent --accept-package-agreements 2>nul
    if %errorlevel% neq 0 (
        echo [91m[X] Не удалось. Скачай вручную: https://www.python.org/downloads/[0m
        start https://www.python.org/downloads/
        pause
        exit /b 1
    )
    set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts"
    setx PATH "%PATH%" >nul 2>&1
    set "PYTHON=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    echo [92m[OK] Python установлен[0m
)
if "%PYTHON%"=="" (for /f "tokens=*" %%i in ('where python 2^>nul') do set "PYTHON=%%i")
echo.

:: ============================================
:: ПРОВЕРКА / УСТАНОВКА TESSERACT
:: ============================================
echo [96m[2/5] Tesseract OCR...[0m
set "TESS_PATH=C:\Program Files\Tesseract-OCR\tesseract.exe"
if exist "%TESS_PATH%" (
    echo [92m[OK] Tesseract найден[0m
) else (
    echo [93m[!] Устанавливаю Tesseract...[0m
    winget install UB-Mannheim.Tesseract --silent --accept-package-agreements 2>nul
    if not exist "%TESS_PATH%" (
        echo [93m    Скачиваю установщик...[0m
        powershell -Command "try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/UB-Mannheim/tesseract/releases/download/v5.3.3.20231005/tesseract-ocr-w64-setup-5.3.3.20231005.exe' -OutFile '%TEMP%\tesseract.exe' } catch { exit 1 }" 2>nul
        if exist "%TEMP%\tesseract.exe" (
            "%TEMP%\tesseract.exe" /S /L=rus+eng /D=C:\Program Files\Tesseract-OCR
            timeout /t 15 /nobreak >nul
            del "%TEMP%\tesseract.exe" 2>nul
        )
    )
    if exist "%TESS_PATH%" (
        echo [92m[OK] Tesseract установлен[0m
    ) else (
        echo [91m[X] Ошибка. Установи вручную: https://github.com/UB-Mannheim/tesseract/releases[0m
        echo    При установке отметь галочку Russian!
        pause
        exit /b 1
    )
)

:: Русский язык
"%TESS_PATH%" --list-langs 2>nul | findstr /i "rus" >nul
if %errorlevel% neq 0 (
    echo [93m    Добавляю русский язык...[0m
    mkdir "C:\Program Files\Tesseract-OCR\tessdata" 2>nul
    powershell -Command "Invoke-WebRequest -Uri 'https://github.com/tesseract-ocr/tessdata/raw/main/rus.traineddata' -OutFile 'C:\Program Files\Tesseract-OCR\tessdata\rus.traineddata'" 2>nul
)

:: PATH
echo %PATH% | findstr /i "Tesseract-OCR" >nul
if %errorlevel% neq 0 (
    setx PATH "%PATH%;C:\Program Files\Tesseract-OCR" >nul 2>&1
    set "PATH=%PATH%;C:\Program Files\Tesseract-OCR"
)
echo.

:: ============================================
:: ВИРТУАЛЬНОЕ ОКРУЖЕНИЕ
:: ============================================
echo [96m[3/5] Виртуальное окружение...[0m
cd /d "%~dp0"
if not exist ".venv\" (
    "%PYTHON%" -m venv .venv 2>nul
    echo [92m[OK] Создано[0m
) else (
    echo [93m[~] Уже есть[0m
)
echo.

:: ============================================
:: ЗАВИСИМОСТИ
:: ============================================
echo [96m[4/5] Зависимости...[0m
call .venv\Scripts\activate.bat 2>nul
pip install --upgrade pip --quiet 2>nul
pip install -r requirements.txt --quiet 2>nul
if %errorlevel% neq 0 (
    pip install -r requirements.txt
)
echo [92m[OK] Готово[0m
echo.

:: ============================================
:: АВТОЗАПУСК
:: ============================================
echo [96m[5/5] Автозапуск...[0m
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_FILE=%STARTUP_DIR%\HuntCodeFetcher.vbs"

(
    echo Set WshShell = CreateObject^("WScript.Shell"^)
    echo WshShell.CurrentDirectory = "%~dp0"
    echo WshShell.Run """" ^& "%~dp0.venv\Scripts\pythonw.exe" ^& """ """ ^& "%~dp0companion.py" ^& """", 0, False
) > "%VBS_FILE%"

:: run.bat для ручного запуска
(
    echo @echo off
    echo cd /d "%~dp0"
    echo call .venv\Scripts\activate.bat
    echo echo.
    echo echo ⚜️  Hunt Code Fetcher v2.0
    echo echo    Иконка в трее ^(правый клик ^→ Настройки^)
    echo echo.
    echo python companion.py
    echo pause
) > "%~dp0run.bat"

echo [92m[OK] Автозапуск настроен[0m
echo.

:: ============================================
:: СОЗДАНИЕ КОНФИГА ПО УМОЛЧАНИЮ
:: ============================================
set "CONFIG_FILE=%USERPROFILE%\.hunt_code_fetcher_config.json"
if not exist "%CONFIG_FILE%" (
    (
        echo {
        echo   "api_url": "http://d22.aurorix.net:25396",
        echo   "token": "",
        echo   "interval": 1.0,
        echo   "only_when_hunt": true,
        echo   "debug": false,
        echo   "region_mode": "auto",
        echo   "custom_region": {"x1": 1400, "y1": 50, "x2": 1850, "y2": 150}
        echo }
    ) > "%CONFIG_FILE%"
    echo [92m[OK] Конфиг создан с URL сервера[0m
) else (
    echo [93m[~] Конфиг уже есть[0m
)
echo.

:: ============================================
:: ФИНАЛ И ЗАПУСК
:: ============================================
echo.
echo [92m╔══════════════════════════════════════════════╗[0m
echo [92m║                                              ║[0m
echo [92m║   ✅  УСТАНОВКА ЗАВЕРШЕНА!                   ║[0m
echo [92m║                                              ║[0m
echo [96m║   ▸ Приложение в трее (рядом с часами)       ║[0m
echo [96m║   ▸ Правый клик → Настройки                  ║[0m
echo [96m║   ▸ Введи ТОКЕН (получи /link в Discord)     ║[0m
echo [96m║   ▸ URL сервера уже заполнен                 ║[0m
echo [92m║                                              ║[0m
echo [92m║   При следующем входе в Windows:            ║[0m
echo [96m║   ▸ Запустится само (бесшумно)              ║[0m
echo [92m║                                              ║[0m
echo [92m╚══════════════════════════════════════════════╝[0m
echo.
echo [95m   Нажми любую клавишу чтобы закрыть...[0m
pause >nul

:: Запуск в фоне
start "" /B "%~dp0.venv\Scripts\pythonw.exe" "%~dp0companion.py"
exit /b 0
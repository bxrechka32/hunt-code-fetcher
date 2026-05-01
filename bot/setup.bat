@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion
title =========================================
title ⚜️ Hunt Code Fetcher - Установка
title =========================================

:: Проверка: не из TEMP ли запущен
echo %~dp0 | findstr /i "TEMP" >nul
if %errorlevel% equ 0 (
    echo.
    echo  [91m[ОШИБКА] Распакуй архив в обычную папку![0m
    echo  [93mНапример: C:\HuntCodeFetcher\[0m
    echo  [93mНе запускай setup.bat прямо из архива![0m
    echo.
    pause
    exit /b 1
)

:: ============================================
:: РАДУЖНЫЙ ASCII-АРТ
:: ============================================
cls
echo [91m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [93m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [92m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [96m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [94m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo [95m████████████████████████████████████████████████████████████████████████████████████████████████████████████[0m
echo.
echo [91m __   __              __            __   ___      ___        __  ___          __         .__                  [0m
echo [91m/  \ /  \  __ __     /  \          /  \  \  \    /  /  ____ ^|__^| \  \        ^|__^|  ____  ^|  ^|__  ___________ [0m
echo [93m\  v  /  ^|  ^|  \   /  v  \   ___  /  v  \  \  \/\/  / _/ ___\^|  ^|  \  \        __  / ___\ ^|  ^|  \/  _ \_  __ \ [0m
echo [92m \   /   ^|  ^|  /  /   _   \ / _ \/   _   \  \      /  \  \___^|  ^|  /   \      / / \  \___^|   Y  \  ___/^|  ^| \/ [0m
echo [96m  \_/    ^|____/  /___/ \___\\___/___/ \___\  \_/\_/    \___  ^>__^| /___/\____/ /_/  \___  ^>___^|  /\___  ^>__^|    [0m
echo [94m                                                            \/          \_____\/          \/     \/     \/        [0m
echo.
echo [95m  ⚜️  Hunt Lobby Code Fetcher v2.0 — Установка (OCR)  ⚜️  [0m
echo [95m  ────────────────────────────────────────────────────  [0m
echo.
echo  [96mЧитает код лобби ПРЯМО С ЭКРАНА через Tesseract OCR[0m
echo.

:: ============================================
:: ПРОВЕРКА ПРАВ АДМИНА
:: ============================================
echo [96m[•] Проверка прав администратора...[0m
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [93m[!] Нет прав администратора.[0m
    echo [93m    Автозапуск НЕ будет настроен.[0m
    echo [93m    Для автозапуска перезапусти от имени Администратора.[0m
    set "AUTOSTART=NO"
) else (
    echo [92m[✓] Права администратора есть[0m
    set "AUTOSTART=YES"
)
echo.

:: ============================================
:: ПРОВЕРКА PYTHON
:: ============================================
echo [96m[1/5] Поиск Python 3.11+...[0m
set "PYTHON="
where python >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('where python') do set "PYTHON=%%i"
) else (
    where python3 >nul 2>&1
    if %errorlevel% equ 0 (
        for /f "tokens=*" %%i in ('where python3') do set "PYTHON=%%i"
    )
)

if "%PYTHON%"=="" (
    echo [91m[X] Python не найден![0m
    echo.
    echo [93mСкачай Python 3.11+ : https://www.python.org/downloads/[0m
    echo [93m⚠️  ОБЯЗАТЕЛЬНО: галочка «Add Python to PATH» при установке![0m
    echo.
    start https://www.python.org/downloads/
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('"%PYTHON%" --version 2^>^&1') do set "PYVER=%%i"
echo [92m[✓] Python %PYVER% найден: %PYTHON%[0m
echo.

:: ============================================
:: ПРОВЕРКА TESSERACT
:: ============================================
echo [96m[2/5] Поиск Tesseract OCR...[0m
set "TESSERACT="

:: Проверка в PATH
where tesseract >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('where tesseract') do set "TESSERACT=%%i"
    echo [92m[✓] Tesseract найден в PATH: %TESSERACT%[0m
    goto :TESSERACT_OK
)

:: Стандартные пути
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" (
    set "TESSERACT=C:\Program Files\Tesseract-OCR\tesseract.exe"
    echo [92m[✓] Tesseract найден: %TESSERACT%[0m
    goto :TESSERACT_OK
)

if exist "C:\Program Files (x86)\Tesseract-OCR\tesseract.exe" (
    set "TESSERACT=C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"
    echo [92m[✓] Tesseract найден: %TESSERACT%[0m
    goto :TESSERACT_OK
)

:: Не найден — установка
echo [93m[!] Tesseract OCR не найден. Нужен для чтения кода с экрана.[0m
echo.
echo [96m    Скачиваю установщик Tesseract...[0m

set "TESS_URL=https://github.com/UB-Mannheim/tesseract/releases/download/v5.3.3.20231005/tesseract-ocr-w64-setup-5.3.3.20231005.exe"
set "TESS_INSTALLER=%TEMP%\tesseract_setup.exe"

powershell -Command "& {Invoke-WebRequest -Uri '%TESS_URL%' -OutFile '%TESS_INSTALLER%'}" 2>nul

if exist "%TESS_INSTALLER%" (
    echo [92m    Скачано! Запускаю установщик...[0m
    echo.
    echo [93m    ╔══════════════════════════════════════════════╗[0m
    echo [93m    ║  ВАЖНО: в установщике отметь галочку:        ║[0m
    echo [93m    ║  ☑ Additional language data → Russian       ║[0m
    echo [93m    ║  Это нужно для лучшего распознавания цифр!   ║[0m
    echo [93m    ╚══════════════════════════════════════════════╝[0m
    echo.
    start /wait "" "%TESS_INSTALLER%"
    del "%TESS_INSTALLER%" 2>nul
    
    :: Проверяем снова
    where tesseract >nul 2>&1
    if %errorlevel% equ 0 (
        echo [92m[✓] Tesseract установлен и добавлен в PATH![0m
    ) else (
        echo [93m[~] Tesseract установлен, но не в PATH. Добавляю...[0m
        set "PATH=%PATH%;C:\Program Files\Tesseract-OCR"
        setx PATH "%PATH%" >nul 2>&1
        echo [92m[✓] PATH обновлён. Перезагрузка может потребоваться.[0m
    )
) else (
    echo [91m[X] Не удалось скачать Tesseract. Установи вручную:[0m
    echo [93m    https://github.com/UB-Mannheim/tesseract/wiki[0m
    pause
    exit /b 1
)

:TESSERACT_OK
echo.

:: ============================================
:: ВИРТУАЛЬНОЕ ОКРУЖЕНИЕ
:: ============================================
echo [96m[3/5] Создание виртуального окружения Python...[0m
cd /d "%~dp0"

if not exist ".venv\" (
    "%PYTHON%" -m venv .venv 2>nul
    if %errorlevel% neq 0 (
        echo [91m[X] Ошибка создания venv. Проверь права на запись в папку.[0m
        echo [93m    Текущая папка: %~dp0[0m
        pause
        exit /b 1
    )
    echo [92m[✓] Виртуальное окружение создано[0m
) else (
    echo [93m[~] Виртуальное окружение уже существует[0m
)
echo.

:: ============================================
:: ЗАВИСИМОСТИ
:: ============================================
echo [96m[4/5] Установка Python-зависимостей...[0m
call .venv\Scripts\activate.bat 2>nul
if %errorlevel% neq 0 (
    echo [91m[X] Не удалось активировать venv[0m
    pause
    exit /b 1
)

echo [96m    Обновляю pip...[0m
pip install --upgrade pip --quiet 2>nul

echo [96m    Устанавливаю пакеты (может занять пару минут)...[0m
pip install -r requirements.txt --quiet 2>nul
if %errorlevel% neq 0 (
    echo [93m[!] Предупреждение при установке. Пробую ещё раз без --quiet...[0m
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [91m[X] Ошибка установки. Проверь интернет и файл requirements.txt[0m
        pause
        exit /b 1
    )
)
echo [92m[✓] Зависимости установлены[0m
echo.

:: ============================================
:: АВТОЗАПУСК
:: ============================================
if "%AUTOSTART%"=="YES" (
    echo [96m[5/5] Настройка автозапуска с Windows...[0m
    
    set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
    set "VBS_FILE=%STARTUP_DIR%\HuntCodeFetcher.vbs"
    set "BAT_FILE=%~dp0start_silent.bat"
    
    :: Создаём скрытый BAT
    (
        echo @echo off
        echo cd /d "%~dp0"
        echo call .venv\Scripts\activate.bat ^>nul 2^>^&1
        echo start "" /B pythonw companion.py
    ) > "%BAT_FILE%"
    
    :: Создаём VBS (запуск без консоли вообще)
    (
        echo Set WshShell = CreateObject^("WScript.Shell"^)
        echo WshShell.Run """" ^& "%BAT_FILE%" ^& """", 0, False
    ) > "%VBS_FILE%"
    
    if exist "%VBS_FILE%" (
        echo [92m[✓] Автозапуск настроен! Приложение будет запускаться беззвучно при старте Windows.[0m
    ) else (
        echo [91m[X] Не удалось создать файл автозапуска[0m
    )
) else (
    echo [96m[5/5] Автозапуск пропущен (нет прав администратора)[0m
    echo [93m    ▸ Запусти setup.bat от имени Администратора для автозапуска[0m
)
echo.

:: ============================================
:: СОЗДАНИЕ ЯРЛЫКА ДЛЯ РУЧНОГО ЗАПУСКА
:: ============================================
(
    echo @echo off
    echo chcp 65001 ^>nul
    echo cd /d "%~dp0"
    echo call .venv\Scripts\activate.bat
    echo echo.
    echo echo ⚜️  Hunt Code Fetcher v2.0 ^(OCR^)
    echo echo    Чтение кода с экрана...
    echo echo    Иконка в трее ^(рядом с часами^)
    echo echo    Правый клик ^→ Настройки
    echo echo.
    echo echo Для выхода: правый клик по иконке ^→ Выход
    echo echo.
    echo python companion.py
    echo pause
) > "%~dp0start.bat"

:: ============================================
:: ФИНАЛЬНОЕ СООБЩЕНИЕ
:: ============================================
echo.
echo [92m╔══════════════════════════════════════════════════════════╗[0m
echo [92m║                                                          ║[0m
echo [92m║   ✅  УСТАНОВКА ЗАВЕРШЕНА!                              ║[0m
echo [92m║                                                          ║[0m
echo [96m║   ▸ Приложение уже в трее (иконка рядом с часами)       ║[0m
echo [96m║   ▸ Правый клик по иконке → Настройки                   ║[0m
echo [96m║   ▸ Введи API URL и Токен (получи /link у бота)        ║[0m
echo [92m║                                                          ║[0m
echo [92m║   📌 После перезагрузки Windows:                         ║[0m
echo [96m║   ▸ Приложение запустится автоматически                 ║[0m
echo [96m║   ▸ Совсем без окон и консолей                          ║[0m
echo [92m║                                                          ║[0m
echo [92m╚══════════════════════════════════════════════════════════╝[0m
echo.
echo [95m   Нажми любую клавишу чтобы закрыть...[0m
pause >nul
exit /b 0
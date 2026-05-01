@echo off
chcp 65001 >nul
cd /d "C:\Users\vanya\Documents\GitHub\hunt-code-fetcher\bot\"
call .venv\Scripts\activate.bat
echo.
echo ⚜️  Hunt Code Fetcher v2.0 (OCR)
echo    Чтение кода с экрана...
echo    Иконка в трее (рядом с часами)
echo    Правый клик → Настройки
echo.
echo Для выхода: правый клик по иконке → Выход
echo.
python companion.py
pause

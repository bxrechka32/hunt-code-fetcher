@echo off
chcp 65001 >nul
cd /d "C:\Users\vanya\Documents\GitHub\hunt-code-fetcher\companion\"
call .venv\Scripts\activate.bat
echo.
echo ⚜️  Hunt Code Fetcher v2.0 (OCR)
echo    Чтение кода с экрана...
echo    Иконка в трее (рядом с часами)
echo.
python companion.py
pause

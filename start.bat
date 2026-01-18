@echo off
chcp 65001 >nul
title PCB Designer Pro - Запуск

echo ============================================
echo    Запуск PCB Designer Pro...
echo ============================================
echo.

REM Проверка наличия виртуального окружения
if not exist venv\Scripts\activate.bat (
    echo [ОШИБКА] Виртуальное окружение не найдено!
    echo Запустите setup.bat для установки
    pause
    exit /b 1
)

REM Активация виртуального окружения
call venv\Scripts\activate.bat

REM Проверка зависимостей
python -c "import PyQt5" 2>nul
if errorlevel 1 (
    echo [ПРЕДУПРЕЖДЕНИЕ] Зависимости не установлены
    echo Устанавливаем зависимости...
    pip install -r requirements.txt
)

echo [✓] Виртуальное окружение активировано
echo [✓] Python: %VIRTUAL_ENV%
echo.

REM Запуск программы
echo Запуск PCB Designer Pro...
echo.
python main.py

REM Если программа закрылась с ошибкой
if errorlevel 1 (
    echo.
    echo [ОШИБКА] Программа завершилась с кодом %errorlevel%
    echo.
    echo Возможные решения:
    echo 1. Запустите update.bat для обновления зависимостей
    echo 2. Проверьте наличие файла main.py
    echo 3. Убедитесь что Python 3.8+ установлен
    echo.
    pause
)
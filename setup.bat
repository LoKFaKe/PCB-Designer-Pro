@echo off
chcp 65001 >nul
echo ============================================
echo    PCB Designer Pro - Установка проекта
echo ============================================
echo.

REM Проверка наличия Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ОШИБКА] Python не установлен!
    echo Установите Python 3.8+ с сайта python.org
    pause
    exit /b 1
)

echo [1/5] Проверка Python...
python --version
echo.

echo [2/5] Создание виртуального окружения...
python -m venv venv
if errorlevel 1 (
    echo [ОШИБКА] Не удалось создать venv
    echo Установите virtualenv: pip install virtualenv
    pause
    exit /b 1
)

echo [3/5] Активация виртуального окружения...
call venv\Scripts\activate.bat

echo [4/5] Установка зависимостей...
pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ПРЕДУПРЕЖДЕНИЕ] Ошибка установки зависимостей
    echo Проверьте файл requirements.txt
)

echo.
echo ============================================
echo    Установка завершена успешно!
echo ============================================
echo.
echo Команды для запуска:
echo   • start.bat     - Запустить программу
echo   • update.bat    - Обновить зависимости
echo   • deactivate    - Выйти из виртуального окружения
echo.
echo Нажмите любую клавишу для запуска программы...
pause >nul

call start.bat
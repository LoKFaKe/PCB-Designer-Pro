@echo off
chcp 65001 >nul
echo ============================================
echo    Обновление PCB Designer Pro
echo ============================================
echo.

if not exist venv\Scripts\activate.bat (
    echo [ОШИБКА] Виртуальное окружение не найдено!
    echo Запустите setup.bat для установки
    pause
    exit /b 1
)

REM Активация виртуального окружения
call venv\Scripts\activate.bat

echo [1/4] Обновление pip...
python -m pip install --upgrade pip

echo [2/4] Обновление PyQt5...
pip install --upgrade PyQt5 pyqt5-tools

echo [3/4] Обновление других зависимостей...
pip install --upgrade Pillow numpy

echo [4/4] Создание актуального requirements.txt...
pip freeze > requirements.txt

echo.
echo [✓] Все зависимости обновлены!
echo.
echo Текущие версии:
python -c "import PyQt5; print(f'PyQt5: {PyQt5.QtCore.PYQT_VERSION_STR}')"
python -c "import sys; print(f'Python: {sys.version}')"

echo.
echo Нажмите любую клавишу для запуска программы...
pause >nul

call start.bat
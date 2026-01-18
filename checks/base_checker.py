"""
Базовый класс для всех проверок
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtCore import Qt


class CheckResult:
    """Результат проверки"""
    
    def __init__(self, check_name: str):
        self.check_name = check_name
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.info: List[str] = []
        self.total_checked = 0
    
    def add_error(self, message: str):
        """Добавить ошибку"""
        self.errors.append(message)
    
    def add_warning(self, message: str):
        """Добавить предупреждение"""
        self.warnings.append(message)
    
    def add_info(self, message: str):
        """Добавить информацию"""
        self.info.append(message)
    
    def increment_checked(self):
        """Увеличить счетчик проверенных элементов"""
        self.total_checked += 1
    
    def is_ok(self) -> bool:
        """Проверка, что нет ошибок"""
        return len(self.errors) == 0
    
    def get_summary(self) -> Dict[str, Any]:
        """Получить сводку результатов"""
        return {
            'name': self.check_name,
            'total': self.total_checked,
            'errors': len(self.errors),
            'warnings': len(self.warnings),
            'info': len(self.info),
            'error_list': self.errors,
            'warning_list': self.warnings,
            'info_list': self.info,
            'status': 'OK' if self.is_ok() else 'ERROR'
        }
    
    def __str__(self) -> str:
        return f"{self.check_name}: проверено {self.total_checked}, ошибок: {len(self.errors)}, предупреждений: {len(self.warnings)}"


class BaseChecker(ABC):
    """Абстрактный базовый класс для всех проверок"""
    
    def __init__(self, check_name: str):
        self.check_name = check_name
        self.result = CheckResult(check_name)
    
    @abstractmethod
    def check(self, *args, **kwargs) -> CheckResult:
        """Выполнить проверку"""
        pass
    
    def calculate_distance(self, x1: float, y1: float, x2: float, y2: float) -> float:
        """Рассчитать расстояние между двумя точками"""
        return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    
    def point_in_bounds(self, x: float, y: float, 
                       min_x: float, min_y: float, 
                       max_x: float, max_y: float) -> bool:
        """Проверить, находится ли точка в границах"""
        return min_x <= x <= max_x and min_y <= y <= max_y
    
    def show_result_dialog(self, parent=None):
        """Показать результат проверки в диалоговом окне"""
        summary = self.result.get_summary()
        
        msg_box = QMessageBox(parent)
        msg_box.setWindowTitle(f"Результат: {self.check_name}")
        
        # Выбираем иконку в зависимости от результата
        if summary['errors'] > 0:
            msg_box.setIcon(QMessageBox.Critical)
        elif summary['warnings'] > 0:
            msg_box.setIcon(QMessageBox.Warning)
        else:
            msg_box.setIcon(QMessageBox.Information)
        
        # Формируем сообщение
        message = f"""
        <h3>{self.check_name}</h3>
        <p>Проверено элементов: <b>{summary['total']}</b></p>
        <p>Ошибок: <b style='color: #e74c3c;'>{summary['errors']}</b></p>
        <p>Предупреждений: <b style='color: #f39c12;'>{summary['warnings']}</b></p>
        <p>Информационных сообщений: <b style='color: #3498db;'>{summary['info']}</b></p>
        <hr>
        """
        
        if summary['error_list']:
            message += "<p><b>Ошибки:</b></p><ul>"
            for error in summary['error_list'][:3]:
                message += f"<li>{error}</li>"
            if len(summary['error_list']) > 3:
                message += f"<li>... и еще {len(summary['error_list']) - 3} ошибок</li>"
            message += "</ul>"
        
        if summary['warning_list']:
            message += "<p><b>Предупреждения:</b></p><ul>"
            for warning in summary['warning_list'][:3]:
                message += f"<li>{warning}</li>"
            if len(summary['warning_list']) > 3:
                message += f"<li>... и еще {len(summary['warning_list']) - 3} предупреждений</li>"
            message += "</ul>"
        
        if summary['info_list']:
            message += "<p><b>Информация:</b></p><ul>"
            for info in summary['info_list'][:2]:
                message += f"<li>{info}</li>"
            if len(summary['info_list']) > 2:
                message += f"<li>... и еще {len(summary['info_list']) - 2} сообщений</li>"
            message += "</ul>"
        
        if summary['status'] == 'OK':
            message += "<p style='color: #27ae60; font-weight: bold;'>✅ Все проверки пройдены успешно!</p>"
        
        msg_box.setText(message)
        msg_box.setTextFormat(Qt.RichText)
        msg_box.setStandardButtons(QMessageBox.Ok)
        
        # Добавляем кнопку для детального просмотра
        if summary['errors'] > 0 or summary['warnings'] > 0:
            details_button = msg_box.addButton("Детали", QMessageBox.ActionRole)
        
        msg_box.exec_()
        
        # Обработка нажатия кнопки "Детали"
        if summary['errors'] > 0 or summary['warnings'] > 0:
            if msg_box.clickedButton() == details_button:
                self.show_detailed_report(parent)
    
    def show_detailed_report(self, parent=None):
        """Показать детальный отчет"""
        from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QPushButton
        
        dialog = QDialog(parent)
        dialog.setWindowTitle(f"Детальный отчет: {self.check_name}")
        dialog.resize(600, 400)
        
        layout = QVBoxLayout()
        
        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        
        report = self.generate_detailed_report()
        text_edit.setHtml(report)
        
        layout.addWidget(text_edit)
        
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        
        dialog.setLayout(layout)
        dialog.exec_()
    
    def generate_detailed_report(self) -> str:
        """Сгенерировать детальный отчет в HTML"""
        summary = self.result.get_summary()
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                h1 {{ color: #2c3e50; }}
                h2 {{ color: #3498db; border-bottom: 2px solid #3498db; padding-bottom: 5px; }}
                .error {{ color: #e74c3c; background-color: #ffebee; padding: 5px; margin: 2px; border-radius: 3px; }}
                .warning {{ color: #f39c12; background-color: #fff3e0; padding: 5px; margin: 2px; border-radius: 3px; }}
                .info {{ color: #3498db; background-color: #e3f2fd; padding: 5px; margin: 2px; border-radius: 3px; }}
                .summary {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin-bottom: 20px; }}
                .status-ok {{ color: #27ae60; font-weight: bold; }}
                .status-error {{ color: #e74c3c; font-weight: bold; }}
            </style>
        </head>
        <body>
            <h1>📋 Отчет проверки: {summary['name']}</h1>
            
            <div class="summary">
                <h2>Сводная информация</h2>
                <p>• Проверено элементов: <b>{summary['total']}</b></p>
                <p>• Статус: <span class="{'status-ok' if summary['status'] == 'OK' else 'status-error'}">{summary['status']}</span></p>
                <p>• Ошибок: <b>{summary['errors']}</b></p>
                <p>• Предупреждений: <b>{summary['warnings']}</b></p>
                <p>• Информационных сообщений: <b>{summary['info']}</b></p>
            </div>
        """
        
        if summary['error_list']:
            html += f"""
            <h2>❌ Ошибки ({summary['errors']})</h2>
            <ol>
            """
            for error in summary['error_list']:
                html += f'<li class="error">{error}</li>'
            html += "</ol>"
        
        if summary['warning_list']:
            html += f"""
            <h2>⚠️ Предупреждения ({summary['warnings']})</h2>
            <ol>
            """
            for warning in summary['warning_list']:
                html += f'<li class="warning">{warning}</li>'
            html += "</ol>"
        
        if summary['info_list']:
            html += f"""
            <h2>ℹ️ Информация ({summary['info']})</h2>
            <ol>
            """
            for info in summary['info_list']:
                html += f'<li class="info">{info}</li>'
            html += "</ol>"
        
        html += """
        </body>
        </html>
        """
        
        return html
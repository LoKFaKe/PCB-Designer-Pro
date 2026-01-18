"""
Диалоговые окна для PCB Designer Pro
"""

from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

class SearchDialog(QDialog):
    """Диалог поиска компонентов"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Поиск компонентов")
        self.setModal(True)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        layout.addWidget(QLabel("Введите текст для поиска:"))
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Например: R1, 1k, 0805")
        layout.addWidget(self.search_input)
        
        # Параметры поиска
        self.cb_name = QCheckBox("Искать в именах (R1, C2)")
        self.cb_name.setChecked(True)
        layout.addWidget(self.cb_name)
        
        self.cb_value = QCheckBox("Искать в номиналах (1k, 100n)")
        self.cb_value.setChecked(True)
        layout.addWidget(self.cb_value)
        
        self.cb_type = QCheckBox("Искать в типах (R, C, IC)")
        layout.addWidget(self.cb_type)
        
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        self.setLayout(layout)
        self.resize(350, 200)
    
    def get_search_text(self):
        return self.search_input.text().strip()
    
    def get_search_params(self):
        return {
            'search_names': self.cb_name.isChecked(),
            'search_values': self.cb_value.isChecked(),
            'search_types': self.cb_type.isChecked()
        }


class StatisticsDialog(QDialog):
    """Диалог статистики проекта"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.setWindowTitle("Статистика проекта")
        self.setModal(True)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        # Получаем статистику
        stats = self.calculate_statistics()
        
        # Отображаем статистику
        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setHtml(stats)
        
        layout.addWidget(text_edit)
        
        # Кнопки
        button_box = QDialogButtonBox(QDialogButtonBox.Close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        self.setLayout(layout)
        self.resize(500, 400)
    
    def calculate_statistics(self):
        stats = self.parent.get_project_statistics()
        
        html = f"""
        <h2>Статистика проекта: {self.parent.project_name}</h2>
        <hr>
        <h3>Общая информация:</h3>
        <p>• Размер платы: {self.parent.board_width} × {self.parent.board_height} мм</p>
        <p>• Всего компонентов: {stats['total_components']}</p>
        <p>• Всего дорожек: {stats['total_tracks']}</p>
        <p>• Плотность размещения: {stats['board_coverage']:.1f}%</p>
        
        <h3>Распределение компонентов:</h3>
        """
        
        for comp_type, count in stats['component_types'].items():
            percentage = (count / stats['total_components']) * 100
            html += f"<p>• {comp_type}: {count} шт. ({percentage:.1f}%)</p>"
        
        html += f"""
        <h3>Плотность соединений:</h3>
        <p>• {stats['connection_density']:.1f}% от максимально возможных</p>
        """
        
        return html
import sys
import json
import os
import math
from datetime import datetime
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

# Попытка импортировать модуль проверок
try:
    from checks.drc_manager import DRCManager  # Исправлена опечатка
    from checks.component_checker import ComponentChecker
    from checks.track_checker import TrackChecker
    from checks.board_checker import BoardChecker
    from checks.short_circuit_checker import ShortCircuitChecker
    CHECKS_AVAILABLE = True
    print("✓ Модуль проверок загружен")
except ImportError as e:
    print(f"⚠ Модуль проверок не загружен: {e}")
    CHECKS_AVAILABLE = False
    print("Используется базовая система проверок")

# ========== КЛАСС CANVAS WIDGET ==========
class CanvasWidget(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.grid_size = 20
        self.setMinimumSize(800, 600)
        self.setStyleSheet("background-color: white; border: 1px solid #cccccc;")
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Рисуем фон платы
        painter.fillRect(self.rect(), QBrush(QColor(255, 255, 255)))
        
        # Рисуем сетку
        if self.parent.grid_visible:
            painter.setPen(QPen(QColor(230, 230, 230), 1))
            for x in range(0, self.width(), self.grid_size):
                painter.drawLine(x, 0, x, self.height())
            for y in range(0, self.height(), self.grid_size):
                painter.drawLine(0, y, self.width(), y)
        
        # Рисуем плату
        board_rect = QRectF(50, 50, 
                           self.parent.board_width * self.parent.scale, 
                           self.parent.board_height * self.parent.scale)
        painter.setBrush(QBrush(QColor(210, 180, 140)))  # Цвет текстолита
        painter.setPen(QPen(QColor(139, 115, 85), 2))
        painter.drawRect(board_rect)
        
        # Рисуем дорожки
        painter.setPen(QPen(QColor(0, 0, 0), 2))
        for track in self.parent.tracks:
            from_comp = self.parent.get_component_by_id(track["from"])
            to_comp = self.parent.get_component_by_id(track["to"])
            if from_comp and to_comp:
                x1 = 50 + from_comp["x"] * self.parent.scale
                y1 = 50 + from_comp["y"] * self.parent.scale
                x2 = 50 + to_comp["x"] * self.parent.scale
                y2 = 50 + to_comp["y"] * self.parent.scale
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        
        # Рисуем компоненты
        for comp in self.parent.components:
            x = 50 + comp["x"] * self.parent.scale
            y = 50 + comp["y"] * self.parent.scale
            
            # Выбор цвета в зависимости от типа компонента
            colors = {
                'R': QColor(255, 0, 0),      # Красный - резистор
                'C': QColor(0, 0, 255),      # Синий - конденсатор
                'IC': QColor(0, 255, 0),     # Зеленый - микросхема
                'D': QColor(255, 255, 0),    # Желтый - диод
                'LED': QColor(255, 165, 0),  # Оранжевый - светодиод
                'Q': QColor(128, 0, 128),    # Фиолетовый - транзистор
                'CONN': QColor(0, 0, 0),     # Черный - разъем
                'SENSOR': QColor(0, 128, 128) # Бирюзовый - датчик
            }
            
            color = colors.get(comp['type'], QColor(128, 128, 128))
            
            # Если компонент выбран, рисуем выделение
            if comp["id"] in self.parent.selected_components:
                painter.setBrush(QBrush(color.lighter(150)))
                painter.setPen(QPen(QColor(0, 100, 255), 2))
                painter.drawEllipse(int(x - 10), int(y - 10), 20, 20)
            
            # Рисуем компонент
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(QColor(0, 0, 0), 1))
            painter.drawEllipse(int(x - 8), int(y - 8), 16, 16)
            
            # Отображаем информацию о компоненте
            if self.parent.cb_names.isChecked() or self.parent.cb_values.isChecked():
                text = ""
                if self.parent.cb_names.isChecked():
                    text += comp["name"]
                if self.parent.cb_values.isChecked() and comp["value"]:
                    if text:
                        text += "\n"
                    text += str(comp["value"])
                
                painter.setPen(QPen(QColor(0, 0, 0)))
                painter.drawText(QRectF(x - 20, y + 10, 40, 30), 
                                Qt.AlignCenter, text)
        
        # Рисуем прямоугольник выделения
        if self.parent.selection_rect:
            painter.setBrush(QBrush(QColor(100, 100, 255, 50)))
            painter.setPen(QPen(QColor(0, 100, 255), 1, Qt.DashLine))
            painter.drawRect(self.parent.selection_rect)
        
        # Рисуем курсор в режиме размещения
        if self.parent.current_mode == "place_component" and self.parent.component_to_place:
            painter.setBrush(QBrush(QColor(255, 0, 0, 100)))
            painter.setPen(QPen(QColor(255, 0, 0), 1))
            cursor_pos = self.parent.cursor_position
            painter.drawEllipse(cursor_pos.x() - 8, cursor_pos.y() - 8, 16, 16)
            
            # Подпись компонента
            comp_type = self.parent.component_types.get(
                self.parent.component_to_place["type"], 
                self.parent.component_to_place["type"]
            )
            text = f"{comp_type}: {self.parent.component_to_place['value']}"
            painter.drawText(cursor_pos.x() + 10, cursor_pos.y(), text)

# ========== КЛАСС PCBDesigner (остальной код остается без изменений) ==========
class PCBDesigner(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # Данные проекта
        self.project_name = "Моя плата"
        self.components = []
        self.tracks = []
        self.board_width = 100
        self.board_height = 80
        self.grid_visible = True
        self.scale = 6.0
        
        # Ограничения
        self.MAX_COMPONENTS = 100  # Ограничение для учебной версии
        
        # Режимы работы
        self.current_mode = "select"
        self.component_to_place = None
        self.track_start_component = None
        
        # Для режима выбора
        self.selected_components = set()
        self.selected_tracks = set()
        self.dragging = False
        self.drag_start_pos = None
        self.selection_rect = None
        
        # Параметры проверок DRC
        self.drc_rules = {
            'min_track_width': 0.3,      # минимальная ширина дорожки (мм)
            'min_component_distance': 1.0, # минимальное расстояние между компонентами (мм)
            'min_track_distance': 0.5,    # минимальное расстояние между дорожками (мм)
            'min_edge_distance': 2.0,     # минимальное расстояние до края платы (мм)
            'max_track_length': 100.0,    # максимальная длина дорожки (мм)
            'allow_overlap': False,       # разрешено ли перекрытие компонентов
            'allow_track_cross': True,    # разрешено ли пересечение дорожек
        }
        
        # История проверок
        self.check_history = []
        
        # Инициализация менеджера проверок
        if CHECKS_AVAILABLE:
            self.drc_manager = DRCManager()  # Исправлено название класса
        else:
            self.drc_manager = None
        
        # Настройка окна
        self.setWindowTitle("PCB Designer Pro")
        self.setGeometry(100, 100, 1600, 1000)
        
        # ========== ЛЕВАЯ ПАНЕЛЬ С ПРОКРУТКОЙ В ЛЕВО-ПРАВО ==========
        # Создаем основной виджет для левой панели
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFixedWidth(350)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        left_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        left_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #cccccc;
                border-radius: 5px;
                background-color: white;
            }
            QScrollBar:vertical {
                border: 1px solid #cccccc;
                background: #f0f0f0;
                width: 12px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #c0c0c0;
                min-height: 20px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background: #a0a0a0;
            }
            QScrollBar:horizontal {
                border: 1px solid #cccccc;
                background: #f0f0f0;
                height: 12px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background: #c0c0c0;
                min-width: 20px;
                border-radius: 5px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #a0a0a0;
            }
        """)
        
        # Создаем контейнер для содержимого левой панели
        self.left_container = QWidget()
        self.left_layout = QVBoxLayout(self.left_container)
        self.left_layout.setAlignment(Qt.AlignTop)
        
        # ========== ПАНЕЛЬ УПРАВЛЕНИЯ ПРОКРУТКОЙ ==========
        scroll_control_widget = QWidget()
        scroll_control_layout = QHBoxLayout(scroll_control_widget)
        scroll_control_layout.setContentsMargins(5, 5, 5, 5)
        
        # Кнопка для сворачивания/разворачивания
        self.toggle_scroll_btn = QPushButton("📋")
        self.toggle_scroll_btn.setToolTip("Свернуть/развернуть панель")
        self.toggle_scroll_btn.setFixedSize(30, 30)
        self.toggle_scroll_btn.setCheckable(True)
        self.toggle_scroll_btn.setChecked(True)
        self.toggle_scroll_btn.clicked.connect(self.toggle_left_panel)
        scroll_control_layout.addWidget(self.toggle_scroll_btn)
        
        # Индикатор прокрутки
        scroll_indicator = QLabel("Прокрутка: ← →")
        scroll_indicator.setStyleSheet("color: #666666; font-size: 10px;")
        scroll_control_layout.addWidget(scroll_indicator)
        
        # Ползунок для изменения ширины панели
        scroll_control_layout.addStretch()
        width_label = QLabel("Ширина:")
        width_label.setStyleSheet("color: #666666;")
        scroll_control_layout.addWidget(width_label)
        
        self.panel_width_slider = QSlider(Qt.Horizontal)
        self.panel_width_slider.setRange(250, 500)
        self.panel_width_slider.setValue(350)
        self.panel_width_slider.setFixedWidth(100)
        self.panel_width_slider.valueChanged.connect(self.change_panel_width)
        scroll_control_layout.addWidget(self.panel_width_slider)
        
        self.left_layout.addWidget(scroll_control_widget)
        
        # Группа "Размер платы"
        group_size = QGroupBox("РАЗМЕР ПЛАТЫ")
        group_size.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #4a86e8;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #4a86e8;
            }
        """)
        size_layout = QGridLayout()
        size_layout.setHorizontalSpacing(10)
        size_layout.setVerticalSpacing(5)
        
        size_layout.addWidget(QLabel("Ширина (мм):"), 0, 0)
        self.board_width_spin = QSpinBox()
        self.board_width_spin.setRange(20, 500)
        self.board_width_spin.setValue(self.board_width)
        self.board_width_spin.valueChanged.connect(self.change_board_size)
        self.board_width_spin.setMinimumWidth(100)
        size_layout.addWidget(self.board_width_spin, 0, 1)
        
        size_layout.addWidget(QLabel("Высота (мм):"), 1, 0)
        self.board_height_spin = QSpinBox()
        self.board_height_spin.setRange(20, 500)
        self.board_height_spin.setValue(self.board_height)
        self.board_height_spin.valueChanged.connect(self.change_board_size)
        self.board_height_spin.setMinimumWidth(100)
        size_layout.addWidget(self.board_height_spin, 1, 1)
        
        size_layout.addWidget(QLabel("Масштаб:"), 2, 0)
        self.scale_slider = QSlider(Qt.Horizontal)
        self.scale_slider.setRange(1, 20)
        self.scale_slider.setValue(int(self.scale))
        self.scale_slider.valueChanged.connect(self.change_scale)
        self.scale_slider.setMinimumWidth(100)
        size_layout.addWidget(self.scale_slider, 2, 1)
        
        # Ползунок для тонкой настройки масштаба
        self.fine_scale_slider = QSlider(Qt.Horizontal)
        self.fine_scale_slider.setRange(1, 100)
        self.fine_scale_slider.setValue(int(self.scale * 5))
        self.fine_scale_slider.valueChanged.connect(self.change_fine_scale)
        self.fine_scale_slider.setMinimumWidth(100)
        size_layout.addWidget(QLabel("Точный масштаб:"), 3, 0)
        size_layout.addWidget(self.fine_scale_slider, 3, 1)
        
        # Стандартные размеры плат
        size_buttons = QHBoxLayout()
        size_buttons.setSpacing(5)
        std_sizes = [
            ("Arduino", (53, 68)),
            ("Rasp Pi", (85, 56)),
            ("ESP32", (52, 28)),
            ("Custom", (100, 80))
        ]
        for name, (w, h) in std_sizes:
            btn = QPushButton(name)
            btn.setMaximumWidth(70)
            btn.clicked.connect(lambda checked, w=w, h=h: self.set_board_size(w, h))
            size_buttons.addWidget(btn)
        size_layout.addLayout(size_buttons, 4, 0, 1, 2)
        
        group_size.setLayout(size_layout)
        self.left_layout.addWidget(group_size)
        
        # Создаем TabWidget для компонентов с фиксированной минимальной шириной
        self.component_tabs = QTabWidget()
        self.component_tabs.setMinimumWidth(300)
        self.component_tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #cccccc;
                border-radius: 3px;
                background: white;
            }
            QTabBar::tab {
                background: #e0e0e0;
                padding: 8px;
                margin-right: 2px;
                border-radius: 3px;
            }
            QTabBar::tab:selected {
                background: #4a86e8;
                color: white;
            }
            QTabBar::tab:hover {
                background: #d0d0d0;
            }
        """)
        
        self.component_tabs.addTab(self.create_resistors_tab(), "Резисторы")
        self.component_tabs.addTab(self.create_capacitors_tab(), "Конденсаторы")
        self.component_tabs.addTab(self.create_ics_tab(), "Микросхемы")
        self.component_tabs.addTab(self.create_semiconductors_tab(), "Полупроводники")
        self.component_tabs.addTab(self.create_connectors_tab(), "Разъемы")
        self.component_tabs.addTab(self.create_sensors_tab(), "Датчики")
        self.component_tabs.addTab(self.create_checks_tab(), "🔍 Проверки")
        
        self.left_layout.addWidget(self.component_tabs)
        
        # Группа "Инструменты"
        group_tools = QGroupBox("ИНСТРУМЕНТЫ")
        group_tools.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #e8a855;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #e8a855;
            }
        """)
        tools_layout = QVBoxLayout()
        tools_layout.setSpacing(5)
        
        self.btn_select = QPushButton("👆 Режим выбора")
        self.btn_select.clicked.connect(self.set_select_mode)
        self.btn_select.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_select)
        
        self.btn_track = QPushButton("🟤 Режим дорожек")
        self.btn_track.clicked.connect(self.set_track_mode)
        self.btn_track.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_track)
        
        self.btn_delete = QPushButton("🗑️ Удалить выделенное")
        self.btn_delete.clicked.connect(self.delete_selected)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_delete)
        
        self.btn_clear = QPushButton("🧹 Очистить всё")
        self.btn_clear.clicked.connect(self.clear_all)
        self.btn_clear.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_clear)
        
        self.btn_check = QPushButton("🔍 Проверить КЗ")
        self.btn_check.clicked.connect(self.check_short)
        self.btn_check.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_check)
        
        self.btn_auto_place = QPushButton("⚡ Авторазмещение")
        self.btn_auto_place.clicked.connect(self.auto_place_components)
        self.btn_auto_place.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_auto_place)
        
        self.btn_stats = QPushButton("📊 Статистика")
        self.btn_stats.clicked.connect(self.show_statistics_dialog)
        self.btn_stats.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_stats)
        
        self.btn_search = QPushButton("🔍 Поиск")
        self.btn_search.clicked.connect(self.search_components)
        self.btn_search.setMinimumWidth(280)
        tools_layout.addWidget(self.btn_search)
        
        # Группа горячих клавиш
        hotkeys_group = QGroupBox("Горячие клавиши")
        hotkeys_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 1px solid #cccccc;
                border-radius: 3px;
                margin-top: 5px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
        """)
        hotkeys_layout = QVBoxLayout()
        
        hotkeys_text = QLabel()
        hotkeys_text.setTextFormat(Qt.RichText)
        hotkeys_text.setText("""
        <b>Основные:</b><br>
        • <b>S</b> - режим выбора<br>
        • <b>T</b> - режим дорожек<br>
        • <b>Del</b> - удалить<br>
        • <b>Ctrl+A</b> - выделить все<br><br>
        <b>Дополнительные:</b><br>
        • <b>F</b> - поиск<br>
        • <b>Ctrl+Shift+S</b> - статистика<br>
        • <b>Ctrl+←/→</b> - прокрутка панели
        """)
        hotkeys_text.setWordWrap(True)
        hotkeys_layout.addWidget(hotkeys_text)
        hotkeys_group.setLayout(hotkeys_layout)
        tools_layout.addWidget(hotkeys_group)
        
        group_tools.setLayout(tools_layout)
        self.left_layout.addWidget(group_tools)
        
        # Группа "Вид"
        group_view = QGroupBox("ВИД")
        group_view.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #6aa84f;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #6aa84f;
            }
        """)
        view_layout = QVBoxLayout()
        view_layout.setSpacing(5)
        
        self.cb_grid = QCheckBox("Показывать сетку")
        self.cb_grid.setChecked(True)
        self.cb_grid.stateChanged.connect(self.toggle_grid)
        view_layout.addWidget(self.cb_grid)
        
        self.cb_names = QCheckBox("Показывать названия")
        self.cb_names.setChecked(True)
        self.cb_names.stateChanged.connect(lambda: self.canvas.update())
        view_layout.addWidget(self.cb_names)
        
        self.cb_values = QCheckBox("Показывать номиналы")
        self.cb_values.setChecked(True)
        self.cb_values.stateChanged.connect(lambda: self.canvas.update())
        view_layout.addWidget(self.cb_values)
        
        # Ползунок для настройки размера сетки
        grid_size_layout = QHBoxLayout()
        grid_size_layout.addWidget(QLabel("Сетка:"))
        self.grid_size_slider = QSlider(Qt.Horizontal)
        self.grid_size_slider.setRange(1, 50)
        self.grid_size_slider.setValue(20)
        self.grid_size_slider.valueChanged.connect(self.change_grid_size)
        self.grid_size_slider.setMinimumWidth(100)
        grid_size_layout.addWidget(self.grid_size_slider)
        self.grid_size_label = QLabel("20px")
        grid_size_layout.addWidget(self.grid_size_label)
        view_layout.addLayout(grid_size_layout)
        
        group_view.setLayout(view_layout)
        self.left_layout.addWidget(group_view)
        
        # Индикатор состояния
        status_widget = QWidget()
        status_layout = QVBoxLayout(status_widget)
        status_layout.setSpacing(5)
        
        self.mode_label = QLabel("Режим: ВЫБОР")
        self.mode_label.setStyleSheet("""
            background: linear-gradient(to right, #4fc3f7, #2196f3);
            padding: 10px;
            border-radius: 5px;
            font-weight: bold;
            color: white;
            text-align: center;
        """)
        self.mode_label.setMinimumWidth(280)
        status_layout.addWidget(self.mode_label)
        
        self.info_label = QLabel(f"Плата: {self.board_width}x{self.board_height} мм")
        self.info_label.setStyleSheet("""
            background: #e8f5e8;
            padding: 8px;
            border-radius: 3px;
            border: 1px solid #c8e6c9;
        """)
        self.info_label.setMinimumWidth(280)
        status_layout.addWidget(self.info_label)
        
        # Индикатор компонентов
        self.components_indicator = QLabel(f"Компоненты: 0/{self.MAX_COMPONENTS}")
        self.components_indicator.setStyleSheet("""
            background: #fff3e0;
            padding: 6px;
            border-radius: 3px;
            border: 1px solid #ffcc80;
            font-size: 11px;
        """)
        self.components_indicator.setMinimumWidth(280)
        status_layout.addWidget(self.components_indicator)
        
        self.left_layout.addWidget(status_widget)
        
        # Добавляем растягивающий элемент в конец
        self.left_layout.addStretch()
        
        # Устанавливаем контейнер в область прокрутки
        left_scroll.setWidget(self.left_container)
        
        # ========== ЦЕНТРАЛЬНАЯ ПАНЕЛЬ ==========
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.addWidget(left_scroll)
        
        self.canvas = CanvasWidget(self)
        main_layout.addWidget(self.canvas, 1)
        
        self.setCentralWidget(central_widget)
        
        # ========== ТУЛБАР ==========
        toolbar = QToolBar()
        self.addToolBar(toolbar)
        
        toolbar.addAction("📁 Новый", self.new_project)
        toolbar.addAction("💾 Сохранить", self.save_project)
        toolbar.addAction("📂 Загрузить", self.load_project)
        toolbar.addSeparator()
        toolbar.addAction("📋 Экспорт BOM", self.export_bom)
        toolbar.addAction("🖼️ Экспорт изображения", self.export_image)
        toolbar.addSeparator()
        toolbar.addAction("← Свернуть панель", self.toggle_left_panel)
        
        # ========== МЕНЮ ==========
        self.create_menu_bar()
        
        # ========== СТАТУС БАР ==========
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("Готов к работе")
        
        # ========== ПАЛИТРА КОМПОНЕНТОВ ==========
        self.component_counter = 0
        self.component_types = {
            'R': 'Резистор', 'C': 'Конденсатор', 'IC': 'Микросхема',
            'D': 'Диод', 'LED': 'Светодиод', 'Q': 'Транзистор',
            'MOSFET': 'MOSFET', 'REG': 'Регулятор', 'CONN': 'Разъем',
            'MOD': 'Модуль', 'SENSOR': 'Датчик'
        }
        
        # СОБЫТИЯ МЫШИ
        self.canvas.mousePressEvent = self.canvas_mouse_press
        self.canvas.mouseMoveEvent = self.canvas_mouse_move
        self.canvas.mouseReleaseEvent = self.canvas_mouse_release
        
        self.cursor_position = QPoint(0, 0)
        
        # Настройка таймера для обновления индикатора
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_indicators)
        self.update_timer.start(1000)
    
    # ========== ВКЛАДКИ КОМПОНЕНТОВ ==========
    def create_resistors_tab(self):
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignTop)
        
        resistor_groups = [
            ("Маломощные (0805)", [
                ("10 Ом", "10"), ("100 Ом", "100"), ("220 Ом", "220"),
                ("470 Ом", "470"), ("1 кОм", "1k"), ("4.7 кОм", "4.7k"),
                ("10 кОм", "10k"), ("47 кОм", "47k"), ("100 кОм", "100k"),
                ("1 МОм", "1M"), ("2.2 кОм", "2.2k"), ("3.3 кОм", "3.3k"),
            ]),
            ("Мощные (1206)", [
                ("0.1 Ом", "0.1"), ("0.22 Ом", "0.22"), ("0.47 Ом", "0.47"),
                ("1 Ом 1W", "1"), ("10 Ом 1W", "10"), ("100 Ом 1W", "100"),
            ])
        ]
        
        for group_name, resistors in resistor_groups:
            group_box = QGroupBox(group_name)
            group_box.setMinimumWidth(280)
            group_layout = QGridLayout()
            group_layout.setHorizontalSpacing(5)
            group_layout.setVerticalSpacing(3)
            
            for i, (name, value) in enumerate(resistors):
                btn = QPushButton(f"🔴 {name}")
                btn.setMaximumWidth(90)
                btn.setToolTip(f"Резистор {name} ({value})")
                btn.clicked.connect(lambda checked, v=value: 
                                   self.set_place_mode("R", v, "0805"))
                group_layout.addWidget(btn, i // 3, i % 3)
            
            group_box.setLayout(group_layout)
            layout.addWidget(group_box)
        
        container.setLayout(layout)
        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)
        tab.setLayout(tab_layout)
        return tab
    
    def create_capacitors_tab(self):
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignTop)
        
        capacitor_groups = [
            ("Керамические (0805)", [
                ("10 пФ", "10p"), ("100 пФ", "100p"), ("1 нФ", "1n"),
                ("10 нФ", "10n"), ("100 нФ", "100n"), ("1 мкФ", "1u"),
            ]),
            ("Электролитические", [
                ("1 мкФ", "1u"), ("10 мкФ", "10u"), ("47 мкФ", "47u"),
                ("100 мкФ", "100u"), ("470 мкФ", "470u"),
            ])
        ]
        
        for group_name, capacitors in capacitor_groups:
            group_box = QGroupBox(group_name)
            group_box.setMinimumWidth(280)
            group_layout = QGridLayout()
            group_layout.setHorizontalSpacing(5)
            group_layout.setVerticalSpacing(3)
            
            for i, (name, value) in enumerate(capacitors):
                btn = QPushButton(f"🔵 {name}")
                btn.setMaximumWidth(90)
                package = "0805" if "Керамические" in group_name else "1210"
                btn.setToolTip(f"Конденсатор {name} ({value})")
                btn.clicked.connect(lambda checked, v=value, p=package: 
                                   self.set_place_mode("C", v, p))
                group_layout.addWidget(btn, i // 3, i % 3)
            
            group_box.setLayout(group_layout)
            layout.addWidget(group_box)
        
        container.setLayout(layout)
        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)
        tab.setLayout(tab_layout)
        return tab
    
    def create_ics_tab(self):
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignTop)
        
        ic_groups = [
            ("Микроконтроллеры", [
                ("ATmega328", "TQFP-32"), ("ESP32", "QFN-48"),
                ("STM32F103", "LQFP-64"),
            ]),
            ("Операционные усилители", [
                ("LM358", "SOIC-8"), ("LM324", "SOIC-14"),
            ]),
            ("Стабилизаторы", [
                ("LM7805", "TO-220"), ("LM317", "TO-220"),
                ("AMS1117", "SOT-223")
            ])
        ]
        
        for group_name, ics in ic_groups:
            group_box = QGroupBox(group_name)
            group_box.setMinimumWidth(280)
            group_layout = QGridLayout()
            group_layout.setHorizontalSpacing(5)
            group_layout.setVerticalSpacing(3)
            
            for i, (name, package) in enumerate(ics):
                btn = QPushButton(f"🟢 {name}")
                btn.setMaximumWidth(120)
                btn.setToolTip(f"Микросхема {name} ({package})")
                btn.clicked.connect(lambda checked, n=name, p=package: 
                                   self.set_place_mode("IC", n, p))
                group_layout.addWidget(btn, i // 2, i % 2)
            
            group_box.setLayout(group_layout)
            layout.addWidget(group_box)
        
        container.setLayout(layout)
        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)
        tab.setLayout(tab_layout)
        return tab
    
    def create_semiconductors_tab(self):
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignTop)
        
        semi_groups = [
            ("Диоды", [
                ("1N4148", "SOD-123"), ("1N4007", "DO-41"),
                ("1N5819", "DO-41"),
            ]),
            ("Светодиоды", [
                ("Red 0805", "0805"), ("Green 0805", "0805"),
                ("Blue 0805", "0805"),
            ]),
            ("Транзисторы", [
                ("BC547", "SOT-23"), ("2N2222", "TO-92"),
                ("2N3904", "SOT-23")
            ])
        ]
        
        for group_name, semiconductors in semi_groups:
            group_box = QGroupBox(group_name)
            group_box.setMinimumWidth(280)
            group_layout = QGridLayout()
            group_layout.setHorizontalSpacing(5)
            group_layout.setVerticalSpacing(3)
            
            for i, (name, package) in enumerate(semiconductors):
                btn = QPushButton(f"🟡 {name}")
                btn.setMaximumWidth(100)
                comp_type = "D" if "Диоды" in group_name else \
                           "LED" if "Светодиоды" in group_name else "Q"
                btn.setToolTip(f"{comp_type} {name} ({package})")
                btn.clicked.connect(lambda checked, t=comp_type, n=name, p=package: 
                                   self.set_place_mode(t, n, p))
                group_layout.addWidget(btn, i // 2, i % 2)
            
            group_box.setLayout(group_layout)
            layout.addWidget(group_box)
        
        container.setLayout(layout)
        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)
        tab.setLayout(tab_layout)
        return tab
    
    def create_connectors_tab(self):
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignTop)
        
        conn_groups = [
            ("USB", [
                ("USB-C", "SMD"), ("Micro-USB", "SMD"),
            ]),
            ("Аудио", [
                ("Jack 3.5mm", "SMD"), ("RCA", "THT"),
            ]),
            ("Питание", [
                ("DC Jack 2.1mm", "THT"), ("Terminal Block", "THT"),
            ])
        ]
        
        for group_name, connectors in conn_groups:
            group_box = QGroupBox(group_name)
            group_box.setMinimumWidth(280)
            group_layout = QGridLayout()
            group_layout.setHorizontalSpacing(5)
            group_layout.setVerticalSpacing(3)
            
            for i, (name, package) in enumerate(connectors):
                btn = QPushButton(f"🔌 {name}")
                btn.setMaximumWidth(100)
                btn.setToolTip(f"Разъем {name} ({package})")
                btn.clicked.connect(lambda checked, n=name, p=package: 
                                   self.set_place_mode("CONN", n, p))
                group_layout.addWidget(btn, i // 2, i % 2)
            
            group_box.setLayout(group_layout)
            layout.addWidget(group_box)
        
        container.setLayout(layout)
        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)
        tab.setLayout(tab_layout)
        return tab
    
    def create_sensors_tab(self):
        tab = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignTop)
        
        sensor_groups = [
            ("Температура/Влажность", [
                ("DHT22", "THT"), ("DHT11", "THT"),
                ("BMP280", "LGA-8")
            ]),
            ("Движение", [
                ("MPU6050", "QFN-24"), ("HC-SR501 PIR", "THT")
            ]),
            ("Расстояние", [
                ("HC-SR04", "THT"), ("VL53L0X", "LGA-12")
            ])
        ]
        
        for group_name, sensors in sensor_groups:
            group_box = QGroupBox(group_name)
            group_box.setMinimumWidth(280)
            group_layout = QGridLayout()
            group_layout.setHorizontalSpacing(5)
            group_layout.setVerticalSpacing(3)
            
            for i, (name, package) in enumerate(sensors):
                btn = QPushButton(f"📡 {name}")
                btn.setMaximumWidth(120)
                comp_type = "SENSOR"
                btn.setToolTip(f"Датчик {name} ({package})")
                btn.clicked.connect(lambda checked, t=comp_type, n=name, p=package: 
                                   self.set_place_mode(t, n, p))
                group_layout.addWidget(btn, i // 2, i % 2)
            
            group_box.setLayout(group_layout)
            layout.addWidget(group_box)
        
        container.setLayout(layout)
        scroll.setWidget(container)
        
        tab_layout = QVBoxLayout(tab)
        tab_layout.addWidget(scroll)
        tab.setLayout(tab_layout)
        return tab
    
    def create_checks_tab(self):
        """Создание вкладки с проверками DRC"""
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignTop)
        
        # Проверка доступности модуля проверок
        if not CHECKS_AVAILABLE:
            error_label = QLabel("⚠️ Модуль проверок не загружен\nСоздайте папку checks с файлами проверок")
            error_label.setStyleSheet("""
                color: #e74c3c;
                padding: 20px;
                text-align: center;
                font-size: 12px;
            """)
            layout.addWidget(error_label)
            
            # Добавляем базовые проверки
            group_basic = QGroupBox("БАЗОВЫЕ ПРОВЕРКИ")
            basic_layout = QVBoxLayout()
            
            btn_basic_check = QPushButton("🔍 Проверить КЗ")
            btn_basic_check.clicked.connect(self.check_short)
            basic_layout.addWidget(btn_basic_check)
            
            btn_basic_collision = QPushButton("🧩 Проверить коллизии")
            btn_basic_collision.clicked.connect(self.check_collisions)
            basic_layout.addWidget(btn_basic_collision)
            
            group_basic.setLayout(basic_layout)
            layout.addWidget(group_basic)
            
            tab.setLayout(layout)
            return tab
        
        # Группа "Правила проверки"
        group_rules = QGroupBox("ПРАВИЛА ПРОВЕРКИ (DRC)")
        group_rules.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #d35400;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #d35400;
            }
        """)
        rules_layout = QFormLayout()
        
        # Минимальная ширина дорожки
        self.track_width_spin = QDoubleSpinBox()
        self.track_width_spin.setRange(0.1, 2.0)
        self.track_width_spin.setValue(self.drc_rules['min_track_width'])
        self.track_width_spin.setSingleStep(0.1)
        self.track_width_spin.setSuffix(" мм")
        rules_layout.addRow("Мин. ширина дорожки:", self.track_width_spin)
        
        # Минимальное расстояние между компонентами
        self.comp_dist_spin = QDoubleSpinBox()
        self.comp_dist_spin.setRange(0.1, 10.0)
        self.comp_dist_spin.setValue(self.drc_rules['min_component_distance'])
        self.comp_dist_spin.setSingleStep(0.1)
        self.comp_dist_spin.setSuffix(" мм")
        rules_layout.addRow("Мин. расстояние компонентов:", self.comp_dist_spin)
        
        # Минимальное расстояние до края
        self.edge_dist_spin = QDoubleSpinBox()
        self.edge_dist_spin.setRange(0.1, 10.0)
        self.edge_dist_spin.setValue(self.drc_rules['min_edge_distance'])
        self.edge_dist_spin.setSingleStep(0.1)
        self.edge_dist_spin.setSuffix(" мм")
        rules_layout.addRow("Мин. расстояние до края:", self.edge_dist_spin)
        
        # Максимальная длина дорожки
        self.max_length_spin = QDoubleSpinBox()
        self.max_length_spin.setRange(10.0, 500.0)
        self.max_length_spin.setValue(self.drc_rules['max_track_length'])
        self.max_length_spin.setSingleStep(10.0)
        self.max_length_spin.setSuffix(" мм")
        rules_layout.addRow("Макс. длина дорожки:", self.max_length_spin)
        
        # Разрешить пересечение дорожек
        self.cb_allow_cross = QCheckBox()
        self.cb_allow_cross.setChecked(self.drc_rules['allow_track_cross'])
        rules_layout.addRow("Разрешить пересечение дорожек:", self.cb_allow_cross)
        
        # Разрешить перекрытие компонентов
        self.cb_allow_overlap = QCheckBox()
        self.cb_allow_overlap.setChecked(self.drc_rules['allow_overlap'])
        rules_layout.addRow("Разрешить перекрытие компонентов:", self.cb_allow_overlap)
        
        group_rules.setLayout(rules_layout)
        layout.addWidget(group_rules)
        
        # Группа "Выполнить проверки"
        group_actions = QGroupBox("ВЫПОЛНИТЬ ПРОВЕРКИ")
        actions_layout = QVBoxLayout()
        
        self.btn_check_all = QPushButton("🔍 Выполнить все проверки")
        self.btn_check_all.clicked.connect(self.run_drc_checks)
        self.btn_check_all.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                font-weight: bold;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        actions_layout.addWidget(self.btn_check_all)
        
        # Отдельные проверки
        self.btn_check_components = QPushButton("🧩 Проверить компоненты")
        self.btn_check_components.clicked.connect(lambda: self.run_single_check('components'))
        actions_layout.addWidget(self.btn_check_components)
        
        self.btn_check_tracks = QPushButton("📏 Проверить дорожки")
        self.btn_check_tracks.clicked.connect(lambda: self.run_single_check('tracks'))
        actions_layout.addWidget(self.btn_check_tracks)
        
        self.btn_check_board = QPushButton("📐 Проверить плату")
        self.btn_check_board.clicked.connect(lambda: self.run_single_check('board'))
        actions_layout.addWidget(self.btn_check_board)
        
        self.btn_check_kz = QPushButton("⚡ Проверить КЗ")
        self.btn_check_kz.clicked.connect(lambda: self.run_single_check('short_circuit'))
        actions_layout.addWidget(self.btn_check_kz)
        
        group_actions.setLayout(actions_layout)
        layout.addWidget(group_actions)
        
        # Группа "История проверок"
        group_history = QGroupBox("📝 ИСТОРИЯ ПРОВЕРОК")
        history_layout = QVBoxLayout()
        
        self.check_list = QListWidget()
        self.check_list.setMaximumHeight(150)
        history_layout.addWidget(self.check_list)
        
        self.btn_clear_history = QPushButton("Очистить историю")
        self.btn_clear_history.clicked.connect(self.clear_check_history)
        history_layout.addWidget(self.btn_clear_history)
        
        group_history.setLayout(history_layout)
        layout.addWidget(group_history)
        
        # Группа "Статистика ошибок"
        group_stats = QGroupBox("📊 СТАТИСТИКА")
        stats_layout = QVBoxLayout()
        
        self.error_stats = QLabel("Проверок не проводилось")
        self.error_stats.setStyleSheet("""
            QLabel {
                padding: 10px;
                background-color: #f8f9fa;
                border-radius: 5px;
                border: 1px solid #dee2e6;
            }
        """)
        stats_layout.addWidget(self.error_stats)
        
        group_stats.setLayout(stats_layout)
        layout.addWidget(group_stats)
        
        tab.setLayout(layout)
        return tab
    
    # ========== МЕТОДЫ ПРОВЕРОК ==========
    
    def run_drc_checks(self):
        """Запустить все проверки DRC"""
        if not self.drc_manager:
            self.show_warning("Модуль проверок не загружен", "Используйте базовые проверки")
            self.run_all_checks_basic()
            return
        
        # Получаем правила из UI
        rules = self.get_drc_rules_from_ui()
        
        try:
            # Выполняем проверки
            results = self.drc_manager.run_all_checks(
                components=self.components,
                tracks=self.tracks,
                board_width=self.board_width,
                board_height=self.board_height,
                custom_rules=rules
            )
            
            # Показываем результаты
            self.show_drc_results(results)
            
            # Добавляем в историю
            timestamp = QDateTime.currentDateTime().toString("hh:mm:ss")
            self.add_to_history(f"Все проверки DRC - Ошибок: {results['total_errors']}, Предупреждений: {results['total_warnings']}", timestamp)
            
        except Exception as e:
            self.show_error("Ошибка выполнения проверок", str(e))
    
    def run_single_check(self, checker_name: str):
        """Запустить одну проверку"""
        if not self.drc_manager:
            self.show_warning("Модуль проверок не загружен", f"Используется базовая проверка {checker_name}")
            
            if checker_name == 'components':
                self.check_components_detailed()
            elif checker_name == 'tracks':
                self.check_tracks_detailed()
            elif checker_name == 'board':
                self.check_board_limits()
            elif checker_name == 'short_circuit':
                self.check_short_detailed()
            return
        
        # Получаем правила
        rules = {checker_name: self.get_drc_rules_from_ui().get(checker_name, {})}
        
        try:
            # Выполняем проверку
            result = self.drc_manager.run_single_check(
                checker_name=checker_name,
                components=self.components,
                tracks=self.tracks,
                board_width=self.board_width,
                board_height=self.board_height,
                custom_rules=rules.get(checker_name, {})
            )
            
            # Показываем результаты
            self.show_single_check_result_dialog(result, checker_name)
            
            # Добавляем в историю
            timestamp = QDateTime.currentDateTime().toString("hh:mm:ss")
            self.add_to_history(f"{checker_name} - Ошибок: {result['errors']}", timestamp)
            
        except Exception as e:
            self.show_error(f"Ошибка выполнения проверки {checker_name}", str(e))
    
    def get_drc_rules_from_ui(self) -> dict:
        """Получить правила DRC из элементов UI"""
        return {
            'components': {
                'min_distance': self.comp_dist_spin.value(),
                'min_edge_distance': self.edge_dist_spin.value(),
                'allow_overlap': self.cb_allow_overlap.isChecked()
            },
            'tracks': {
                'min_width': self.track_width_spin.value(),
                'max_length': self.max_length_spin.value(),
                'allow_self_connect': False
            },
            'short_circuit': {
                'allow_crossing': self.cb_allow_cross.isChecked()
            }
        }
    
    def show_drc_results(self, results: dict):
        """Показать результаты DRC проверок"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Результаты проверок DRC")
        dialog.resize(800, 600)
        
        layout = QVBoxLayout()
        
        # Заголовок с общей статистикой
        status_color = '#e74c3c' if results['status'] == 'FAILED' else '#f39c12' if results['status'] == 'WARNING' else '#27ae60'
        status_text = {'FAILED': '❌ ЕСТЬ ОШИБКИ', 'WARNING': '⚠️ ЕСТЬ ПРЕДУПРЕЖДЕНИЯ', 'PASSED': '✅ ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ'}.get(results['status'], results['status'])
        
        header = QLabel(f"""
        <h2>🎯 Результаты проверок DRC</h2>
        <div style='background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 10px;'>
            <p><b>Общий статус:</b> <span style='color: {status_color}; font-weight: bold;'>{status_text}</span></p>
            <p><b>Всего проверок:</b> {results['total_checks']}</p>
            <p><b>Ошибок:</b> <span style='color: #e74c3c;'>{results['total_errors']}</span></p>
            <p><b>Предупреждений:</b> <span style='color: #f39c12;'>{results['total_warnings']}</span></p>
            <p><b>Дата проверки:</b> {datetime.fromisoformat(results['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        """)
        header.setTextFormat(Qt.RichText)
        layout.addWidget(header)
        
        # Вкладки для каждой проверки
        tabs = QTabWidget()
        
        for checker_name, summary in results['checks'].items():
            tab = self.create_check_result_tab(summary)
            # Преобразуем имя проверки в читаемый вид
            tab_name = checker_name.replace('_', ' ').title()
            if checker_name == 'short_circuit':
                tab_name = 'Короткие замыкания'
            tabs.addTab(tab, tab_name)
        
        layout.addWidget(tabs)
        
        # Кнопки
        button_box = QDialogButtonBox()
        btn_close = button_box.addButton("Закрыть", QDialogButtonBox.RejectRole)
        btn_export = button_box.addButton("Экспорт отчета", QDialogButtonBox.ActionRole)
        
        btn_close.clicked.connect(dialog.accept)
        btn_export.clicked.connect(lambda: self.export_drc_report(results))
        
        layout.addWidget(button_box)
        dialog.setLayout(layout)
        dialog.exec_()
    
    def create_check_result_tab(self, summary: dict) -> QWidget:
        """Создать вкладку с результатами проверки"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Статистика проверки
        status_color = '#e74c3c' if summary['errors'] > 0 else '#27ae60' if summary['warnings'] == 0 else '#f39c12'
        status_text = '❌ ЕСТЬ ОШИБКИ' if summary['errors'] > 0 else '✅ УСПЕШНО' if summary['warnings'] == 0 else '⚠️ ЕСТЬ ПРЕДУПРЕЖДЕНИЯ'
        
        stats = QLabel(f"""
        <div style='background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 10px;'>
            <h3>{summary['name']}</h3>
            <p><b>Статус:</b> <span style='color: {status_color}; font-weight: bold;'>{status_text}</span></p>
            <p><b>Проверено элементов:</b> {summary['total']}</p>
            <p><b>Ошибок:</b> <span style='color: #e74c3c;'>{summary['errors']}</span></p>
            <p><b>Предупреждений:</b> <span style='color: #f39c12;'>{summary['warnings']}</span></p>
            <p><b>Информационных сообщений:</b> {summary['info']}</p>
        </div>
        """)
        stats.setTextFormat(Qt.RichText)
        layout.addWidget(stats)
        
        # Списки ошибок и предупреждений
        if summary['error_list']:
            error_group = QGroupBox(f"❌ Ошибки ({len(summary['error_list'])})")
            error_group.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #e74c3c;
                }
                QGroupBox::title {
                    color: #e74c3c;
                }
            """)
            error_layout = QVBoxLayout()
            
            error_text = QTextEdit()
            error_text.setReadOnly(True)
            error_text.setPlainText('\n'.join(summary['error_list']))
            error_text.setStyleSheet("""
                QTextEdit {
                    background-color: #ffebee;
                    border: 1px solid #ef9a9a;
                    border-radius: 3px;
                }
            """)
            error_layout.addWidget(error_text)
            
            error_group.setLayout(error_layout)
            layout.addWidget(error_group)
        
        if summary['warning_list']:
            warning_group = QGroupBox(f"⚠️ Предупреждения ({len(summary['warning_list'])})")
            warning_group.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #f39c12;
                }
                QGroupBox::title {
                    color: #f39c12;
                }
            """)
            warning_layout = QVBoxLayout()
            
            warning_text = QTextEdit()
            warning_text.setReadOnly(True)
            warning_text.setPlainText('\n'.join(summary['warning_list']))
            warning_text.setStyleSheet("""
                QTextEdit {
                    background-color: #fff3e0;
                    border: 1px solid #ffcc80;
                    border-radius: 3px;
                }
            """)
            warning_layout.addWidget(warning_text)
            
            warning_group.setLayout(warning_layout)
            layout.addWidget(warning_group)
        
        if summary['info_list']:
            info_group = QGroupBox(f"ℹ️ Информация ({len(summary['info_list'])})")
            info_layout = QVBoxLayout()
            
            info_text = QTextEdit()
            info_text.setReadOnly(True)
            info_text.setPlainText('\n'.join(summary['info_list']))
            info_text.setStyleSheet("""
                QTextEdit {
                    background-color: #e3f2fd;
                    border: 1px solid #90caf9;
                    border-radius: 3px;
                }
            """)
            info_layout.addWidget(info_text)
            
            info_group.setLayout(info_layout)
            layout.addWidget(info_group)
        
        # Если нет ошибок и предупреждений
        if not summary['error_list'] and not summary['warning_list']:
            success_label = QLabel("✅ Все проверки пройдены успешно!")
            success_label.setStyleSheet("""
                QLabel {
                    color: #27ae60;
                    font-weight: bold;
                    font-size: 16px;
                    padding: 30px;
                    text-align: center;
                    background-color: #d4edda;
                    border: 2px solid #c3e6cb;
                    border-radius: 5px;
                }
            """)
            success_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(success_label)
        
        tab.setLayout(layout)
        return tab
    
    def show_single_check_result_dialog(self, result: dict, checker_name: str):
        """Показать результат одной проверки в диалоговом окне"""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Результат: {checker_name.replace('_', ' ').title()}")
        dialog.resize(600, 400)
        
        layout = QVBoxLayout()
        
        # Статистика
        status_color = '#e74c3c' if result['errors'] > 0 else '#27ae60' if result['warnings'] == 0 else '#f39c12'
        
        stats = QLabel(f"""
        <div style='background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 10px;'>
            <h3>{result['name']}</h3>
            <p><b>Статус:</b> <span style='color: {status_color};'>{result['status']}</span></p>
            <p><b>Проверено:</b> {result['total']}</p>
            <p><b>Ошибок:</b> {result['errors']}</p>
            <p><b>Предупреждений:</b> {result['warnings']}</p>
        </div>
        """)
        stats.setTextFormat(Qt.RichText)
        layout.addWidget(stats)
        
        # Детали
        if result['error_list'] or result['warning_list']:
            details = QTextEdit()
            details.setReadOnly(True)
            
            text = ""
            if result['error_list']:
                text += "ОШИБКИ:\n" + "\n".join([f"• {e}" for e in result['error_list']]) + "\n\n"
            if result['warning_list']:
                text += "ПРЕДУПРЕЖДЕНИЯ:\n" + "\n".join([f"• {w}" for w in result['warning_list']])
            
            details.setPlainText(text)
            layout.addWidget(details)
        else:
            success = QLabel("✅ Все проверки пройдены успешно!")
            success.setAlignment(Qt.AlignCenter)
            success.setStyleSheet("color: #27ae60; font-weight: bold; font-size: 14px; padding: 20px;")
            layout.addWidget(success)
        
        # Кнопка закрытия
        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(dialog.accept)
        layout.addWidget(btn_close)
        
        dialog.setLayout(layout)
        dialog.exec_()
    
    def export_drc_report(self, results: dict):
        """Экспортировать отчет DRC"""
        if not self.drc_manager:
            self.show_warning("Экспорт отчета", "Модуль проверок не загружен")
            return
        
        filename, _ = QFileDialog.getSaveFileName(
            self, "Экспорт отчета DRC",
            f"{self.project_name}_drc_report.txt",
            "Текстовые файлы (*.txt);;Все файлы (*)"
        )
        
        if filename:
            success, message = self.drc_manager.export_report(results, filename)
            if success:
                self.show_message(f"Отчет сохранен: {filename}")
                QMessageBox.information(self, "Успех", message)
            else:
                QMessageBox.warning(self, "Ошибка", message)
    
    def add_to_history(self, message: str, timestamp: str):
        """Добавить запись в историю проверок"""
        self.check_history.append({
            'time': timestamp,
            'message': message
        })
        
        # Обновляем список
        self.check_list.clear()
        for item in self.check_history[-10:]:  # Последние 10 записей
            self.check_list.addItem(f"[{item['time']}] {item['message']}")
        
        # Обновляем статистику
        self.update_error_stats()
    
    def clear_check_history(self):
        """Очистить историю проверок"""
        self.check_history.clear()
        self.check_list.clear()
        self.error_stats.setText("История проверок очищена")
    
    def update_error_stats(self):
        """Обновить статистику ошибок"""
        if not self.check_history:
            self.error_stats.setText("Проверок не проводилось")
            return
        
        # Подсчитываем статистику из последних 5 проверок
        recent_checks = self.check_history[-5:]
        total_errors = 0
        total_warnings = 0
        
        for item in recent_checks:
            # Извлекаем числа из сообщения
            import re
            errors_match = re.search(r'Ошибок:\s*(\d+)', item['message'])
            warnings_match = re.search(r'Предупреждений:\s*(\d+)', item['message'])
            
            if errors_match:
                total_errors += int(errors_match.group(1))
            if warnings_match:
                total_warnings += int(warnings_match.group(1))
        
        self.error_stats.setText(
            f"Последние 5 проверок:\n"
            f"Ошибок: {total_errors}\n"
            f"Предупреждений: {total_warnings}"
        )
    
    # ========== БАЗОВЫЕ МЕТОДЫ ПРОВЕРОК (если модуль не загружен) ==========
    
    def run_all_checks_basic(self):
        """Выполнить все базовые проверки"""
        results = {
            'total': 0,
            'errors': 0,
            'warnings': 0,
            'checks': []
        }
        
        # Выполняем все проверки
        results['checks'].append(self.check_components_detailed(show_dialog=False))
        results['checks'].append(self.check_tracks_detailed(show_dialog=False))
        results['checks'].append(self.check_board_limits(show_dialog=False))
        results['checks'].append(self.check_short_detailed(show_dialog=False))
        
        # Подсчитываем статистику
        for check in results['checks']:
            results['total'] += check.get('total', 0)
            results['errors'] += check.get('errors', 0)
            results['warnings'] += check.get('warnings', 0)
        
        # Показываем результаты
        self.show_check_results_basic(results)
    
    def check_components_detailed(self, show_dialog=True):
        """Детальная проверка компонентов (базовая версия)"""
        errors = []
        warnings = []
        
        for i, comp in enumerate(self.components):
            # Проверяем расстояние до края платы
            if comp['x'] < self.drc_rules['min_edge_distance']:
                warnings.append(f"{comp['name']}: слишком близко к левому краю ({comp['x']:.1f} мм)")
            if comp['x'] > self.board_width - self.drc_rules['min_edge_distance']:
                warnings.append(f"{comp['name']}: слишком близко к правому краю ({self.board_width - comp['x']:.1f} мм)")
            if comp['y'] < self.drc_rules['min_edge_distance']:
                warnings.append(f"{comp['name']}: слишком близко к верхнему краю ({comp['y']:.1f} мм)")
            if comp['y'] > self.board_height - self.drc_rules['min_edge_distance']:
                warnings.append(f"{comp['name']}: слишком близко к нижнему краю ({self.board_height - comp['y']:.1f} мм)")
        
        # Проверяем расстояние между компонентами
        for i in range(len(self.components)):
            for j in range(i + 1, len(self.components)):
                comp1 = self.components[i]
                comp2 = self.components[j]
                distance = self.calculate_distance(comp1, comp2)
                
                if distance < self.drc_rules['min_component_distance']:
                    errors.append(f"{comp1['name']} и {comp2['name']}: слишком близко ({distance:.1f} мм)")
        
        result = {
            'name': 'Проверка компонентов',
            'total': len(self.components),
            'errors': len(errors),
            'warnings': len(warnings),
            'error_list': errors,
            'warning_list': warnings
        }
        
        if show_dialog:
            self.show_single_check_result_basic(result)
        
        return result
    
    def check_tracks_detailed(self, show_dialog=True):
        """Детальная проверка дорожек (базовая версия)"""
        errors = []
        warnings = []
        
        for i, track in enumerate(self.tracks):
            from_comp = self.get_component_by_id(track["from"])
            to_comp = self.get_component_by_id(track["to"])
            
            if not from_comp or not to_comp:
                errors.append(f"Дорожка {i+1}: неверные ссылки на компоненты")
                continue
            
            # Проверяем длину дорожки
            length = self.calculate_track_length(track)
            if length > self.drc_rules['max_track_length']:
                errors.append(f"Дорожка {i+1}: слишком длинная ({length:.1f} мм)")
        
        result = {
            'name': 'Проверка дорожек',
            'total': len(self.tracks),
            'errors': len(errors),
            'warnings': len(warnings),
            'error_list': errors,
            'warning_list': warnings
        }
        
        if show_dialog:
            self.show_single_check_result_basic(result)
        
        return result
    
    def check_board_limits(self, show_dialog=True):
        """Проверка выхода за границы платы"""
        errors = []
        warnings = []
        
        # Проверяем компоненты
        for comp in self.components:
            if comp['x'] < 0 or comp['x'] > self.board_width or comp['y'] < 0 or comp['y'] > self.board_height:
                errors.append(f"{comp['name']} выходит за границы платы")
        
        result = {
            'name': 'Проверка границ платы',
            'total': len(self.components),
            'errors': len(errors),
            'warnings': len(warnings),
            'error_list': errors,
            'warning_list': warnings
        }
        
        if show_dialog:
            self.show_single_check_result_basic(result)
        
        return result
    
    def check_short_detailed(self, show_dialog=True):
        """Детальная проверка коротких замыканий (базовая версия)"""
        errors = []
        warnings = []
        
        if not self.tracks:
            result = {
                'name': 'Проверка КЗ',
                'total': 0,
                'errors': 0,
                'warnings': 0,
                'error_list': [],
                'warning_list': []
            }
            
            if show_dialog:
                self.show_single_check_result_basic(result)
            return result
        
        # Собираем все сегменты дорожек
        track_segments = []
        for track in self.tracks:
            from_comp = self.get_component_by_id(track["from"])
            to_comp = self.get_component_by_id(track["to"])
            if from_comp and to_comp:
                track_segments.append((
                    (from_comp["x"], from_comp["y"]),
                    (to_comp["x"], to_comp["y"])
                ))
        
        # Проверяем пересечения
        intersections = []
        for i in range(len(track_segments)):
            for j in range(i + 1, len(track_segments)):
                if self.lines_intersect(track_segments[i], track_segments[j]):
                    intersections.append((i, j))
        
        if intersections and not self.drc_rules['allow_track_cross']:
            for i, j in intersections[:3]:
                errors.append(f"Пересечение дорожки {i+1} с дорожкой {j+1}")
            if len(intersections) > 3:
                errors.append(f"... и еще {len(intersections) - 3} пересечений")
        
        result = {
            'name': 'Проверка КЗ',
            'total': len(self.tracks),
            'errors': len(errors),
            'warnings': len(warnings),
            'error_list': errors,
            'warning_list': warnings
        }
        
        if show_dialog:
            self.show_single_check_result_basic(result)
        
        return result
    
    def show_check_results_basic(self, results):
        """Показать результаты всех базовых проверок"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Результаты проверок")
        dialog.resize(500, 400)
        
        layout = QVBoxLayout()
        
        # Сводная статистика
        total_errors = sum(check.get('errors', 0) for check in results['checks'])
        total_warnings = sum(check.get('warnings', 0) for check in results['checks'])
        
        summary = QLabel(f"""
        <h3>📊 Сводная статистика:</h3>
        <p>Всего проверок: {results['total']}</p>
        <p>Ошибок: <span style='color: #e74c3c;'>{total_errors}</span></p>
        <p>Предупреждений: <span style='color: #f39c12;'>{total_warnings}</span></p>
        <p>Статус: <b>{'❌ Есть ошибки' if total_errors > 0 else '✅ Все проверки пройдены'}</b></p>
        """)
        summary.setTextFormat(Qt.RichText)
        layout.addWidget(summary)
        
        # Детали по проверкам
        for check in results['checks']:
            group = QGroupBox(check['name'])
            group_layout = QVBoxLayout()
            
            stats = QLabel(f"Проверено: {check['total']} | Ошибок: {check['errors']} | Предупреждений: {check['warnings']}")
            group_layout.addWidget(stats)
            
            if check['error_list']:
                errors_text = QTextEdit()
                errors_text.setReadOnly(True)
                errors_text.setPlainText('\n'.join(check['error_list'][:3]))
                errors_text.setMaximumHeight(60)
                group_layout.addWidget(QLabel("Ошибки:"))
                group_layout.addWidget(errors_text)
            
            group.setLayout(group_layout)
            layout.addWidget(group)
        
        # Кнопка закрытия
        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(dialog.accept)
        layout.addWidget(btn_close)
        
        dialog.setLayout(layout)
        dialog.exec_()
    
    def show_single_check_result_basic(self, result):
        """Показать результат одной базовой проверки"""
        msg = f"<h3>{result['name']}</h3>"
        msg += f"<p>Проверено: <b>{result['total']}</b></p>"
        msg += f"<p>Ошибок: <b style='color: #e74c3c;'>{result['errors']}</b></p>"
        msg += f"<p>Предупреждений: <b style='color: #f39c12;'>{result['warnings']}</b></p>"
        
        if result['error_list']:
            msg += "<p><b>Ошибки:</b></p><ul>"
            for error in result['error_list'][:3]:
                msg += f"<li>{error}</li>"
            if len(result['error_list']) > 3:
                msg += f"<li>... и еще {len(result['error_list']) - 3} ошибок</li>"
            msg += "</ul>"
        
        if result['warning_list']:
            msg += "<p><b>Предупреждения:</b></p><ul>"
            for warning in result['warning_list'][:3]:
                msg += f"<li>{warning}</li>"
            if len(result['warning_list']) > 3:
                msg += f"<li>... и еще {len(result['warning_list']) - 3} предупреждений</li>"
            msg += "</ul>"
        
        if not result['error_list'] and not result['warning_list']:
            msg += "<p style='color: #27ae60; font-weight: bold;'>✅ Все проверки пройдены успешно!</p>"
        
        QMessageBox.information(self, result['name'], msg)
    
    # ========== ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ПРОВЕРОК ==========
    
    def calculate_track_length(self, track):
        """Рассчитать длину дорожки"""
        from_comp = self.get_component_by_id(track["from"])
        to_comp = self.get_component_by_id(track["to"])
        
        if from_comp and to_comp:
            dx = from_comp['x'] - to_comp['x']
            dy = from_comp['y'] - to_comp['y']
            return (dx**2 + dy**2)**0.5
        
        return 0
    
    def calculate_distance(self, comp1, comp2):
        """Рассчитать расстояние между двумя компонентами"""
        dx = comp1['x'] - comp2['x']
        dy = comp1['y'] - comp2['y']
        return (dx**2 + dy**2)**0.5
    
    def get_component_by_id(self, comp_id):
        """Найти компонент по ID"""
        for comp in self.components:
            if comp['id'] == comp_id:
                return comp
        return None
    
    def lines_intersect(self, line1, line2):
        """Проверка пересечения двух отрезков"""
        (x1, y1), (x2, y2) = line1
        (x3, y3), (x4, y4) = line2
        
        def ccw(A, B, C):
            return (C[1]-A[1]) * (B[0]-A[0]) > (B[1]-A[1]) * (C[0]-A[0])
        
        return ccw((x1,y1), (x3,y3), (x4,y4)) != ccw((x2,y2), (x3,y3), (x4,y4)) and \
               ccw((x1,y1), (x2,y2), (x3,y3)) != ccw((x1,y1), (x2,y2), (x4,y4))
    
    # ========== ОСТАЛЬНЫЕ МЕТОДЫ КЛАССА PCBDesigner ==========
    
    def change_panel_width(self, width):
        """Изменение ширины боковой панели"""
        scroll_area = self.left_container.parent().parent()
        if isinstance(scroll_area, QScrollArea):
            scroll_area.setFixedWidth(width)
            self.show_message(f"Ширина панели: {width}px")
    
    def toggle_left_panel(self):
        """Свернуть/развернуть боковую панель"""
        scroll_area = self.left_container.parent().parent()
        if isinstance(scroll_area, QScrollArea):
            if self.toggle_scroll_btn.isChecked():
                scroll_area.show()
                self.toggle_scroll_btn.setText("📋")
                self.status_bar.showMessage("Боковая панель развернута", 2000)
            else:
                scroll_area.hide()
                self.toggle_scroll_btn.setText("📂")
                self.status_bar.showMessage("Боковая панель свернута", 2000)
    
    def change_grid_size(self, size):
        """Изменение размера сетки"""
        self.grid_size_label.setText(f"{size}px")
        self.canvas.grid_size = size
        self.canvas.update()
    
    def change_fine_scale(self, value):
        """Точная настройка масштаба"""
        self.scale = value / 5.0
        self.scale_slider.setValue(int(self.scale))
        self.canvas.update()
    
    def update_indicators(self):
        """Обновление индикаторов состояния"""
        self.components_indicator.setText(f"Компоненты: {len(self.components)}/{self.MAX_COMPONENTS}")
        
        # Изменение цвета индикатора при приближении к лимиту
        if len(self.components) > self.MAX_COMPONENTS * 0.8:
            self.components_indicator.setStyleSheet("""
                background: #ffebee;
                padding: 6px;
                border-radius: 3px;
                border: 1px solid #ef9a9a;
                font-size: 11px;
                color: #c62828;
                font-weight: bold;
            """)
        else:
            self.components_indicator.setStyleSheet("""
                background: #fff3e0;
                padding: 6px;
                border-radius: 3px;
                border: 1px solid #ffcc80;
                font-size: 11px;
            """)
    
    def create_menu_bar(self):
        """Создание меню приложения"""
        menubar = self.menuBar()
        
        # Меню Файл
        file_menu = menubar.addMenu("📁 Файл")
        file_menu.addAction("Новый проект", self.new_project, "Ctrl+N")
        file_menu.addAction("Открыть...", self.load_project, "Ctrl+O")
        file_menu.addAction("Сохранить", self.save_project, "Ctrl+S")
        file_menu.addAction("Сохранить как...", self.save_project_as)
        file_menu.addSeparator()
        file_menu.addAction("Экспорт BOM", self.export_bom)
        file_menu.addAction("Экспорт изображения", self.export_image)
        file_menu.addSeparator()
        file_menu.addAction("Выход", self.close, "Ctrl+Q")
        
        # Меню Вид
        view_menu = menubar.addMenu("👁️ Вид")
        view_menu.addAction("Показать/скрыть боковую панель", self.toggle_left_panel, "Ctrl+P")
        view_menu.addSeparator()
        view_menu.addAction("Увеличить масштаб", self.zoom_in, "Ctrl++")
        view_menu.addAction("Уменьшить масштаб", self.zoom_out, "Ctrl+-")
        view_menu.addAction("Сбросить масштаб", self.reset_zoom, "Ctrl+0")
        
        # Меню Правка
        edit_menu = menubar.addMenu("✏️ Правка")
        edit_menu.addAction("Выделить все", self.select_all, "Ctrl+A")
        edit_menu.addAction("Снять выделение", self.clear_selection)
        edit_menu.addSeparator()
        edit_menu.addAction("Поиск компонентов", self.search_components, "F")
        
        # Меню Инструменты
        tools_menu = menubar.addMenu("🔧 Инструменты")
        tools_menu.addAction("Авторазмещение", self.auto_place_components)
        tools_menu.addAction("Проверить КЗ", self.check_short)
        tools_menu.addAction("Проверить коллизии", self.check_collisions)
        tools_menu.addAction("Статистика проекта", self.show_statistics_dialog, "Ctrl+Shift+S")
        tools_menu.addSeparator()
        tools_menu.addAction("Выполнить все проверки", self.run_drc_checks, "Ctrl+Shift+C")
        
        # Меню Справка
        help_menu = menubar.addMenu("❓ Справка")
        help_menu.addAction("Руководство пользователя", self.show_help)
        help_menu.addAction("О программе", self.show_about)
    
    def change_board_size(self):
        self.board_width = self.board_width_spin.value()
        self.board_height = self.board_height_spin.value()
        self.info_label.setText(f"Плата: {self.board_width}x{self.board_height} мм")
        self.canvas.update()
    
    def set_board_size(self, width, height):
        self.board_width = width
        self.board_height = height
        self.board_width_spin.setValue(width)
        self.board_height_spin.setValue(height)
        self.info_label.setText(f"Плата: {self.board_width}x{self.board_height} мм")
        self.canvas.update()
    
    def change_scale(self):
        self.scale = self.scale_slider.value()
        self.fine_scale_slider.setValue(int(self.scale * 5))
        self.canvas.update()
    
    def zoom_in(self):
        """Увеличить масштаб"""
        if self.scale < 20:
            self.scale += 1
            self.scale_slider.setValue(int(self.scale))
            self.fine_scale_slider.setValue(int(self.scale * 5))
            self.canvas.update()
            self.show_message(f"Масштаб: {self.scale}x")
    
    def zoom_out(self):
        """Уменьшить масштаб"""
        if self.scale > 1:
            self.scale -= 1
            self.scale_slider.setValue(int(self.scale))
            self.fine_scale_slider.setValue(int(self.scale * 5))
            self.canvas.update()
            self.show_message(f"Масштаб: {self.scale}x")
    
    def reset_zoom(self):
        """Сбросить масштаб"""
        self.scale = 6.0
        self.scale_slider.setValue(int(self.scale))
        self.fine_scale_slider.setValue(int(self.scale * 5))
        self.canvas.update()
        self.show_message("Масштаб сброшен")
    
    def set_place_mode(self, comp_type, value, package):
        self.clear_selection()
        self.current_mode = "place_component"
        self.component_to_place = {"type": comp_type, "value": value, "package": package}
        
        type_name = self.component_types.get(comp_type, comp_type)
        self.mode_label.setText(f"Режим: РАЗМЕЩЕНИЕ\n{type_name}: {value}")
        self.status_bar.showMessage(f"Кликните на плату для размещения {type_name} {value}")
    
    def set_track_mode(self):
        self.clear_selection()
        self.current_mode = "draw_track"
        self.track_start_component = None
        self.mode_label.setText("Режим: ДОРОЖКИ")
        self.status_bar.showMessage("Выберите первый компонент для дорожки")
    
    def set_select_mode(self):
        self.clear_selection()
        self.current_mode = "select"
        self.component_to_place = None
        self.track_start_component = None
        self.mode_label.setText("Режим: ВЫБОР")
        self.status_bar.showMessage("Режим выбора: кликните на компонент")
        self.canvas.update()
    
    def canvas_mouse_press(self, event):
        x_pixel = event.x()
        y_pixel = event.y()
        x_board, y_board = self.pixel_to_board(x_pixel, y_pixel)
        
        if not (0 <= x_board <= self.board_width and 0 <= y_board <= self.board_height):
            return
        
        if self.current_mode == "place_component":
            self.place_component(x_board, y_board)
        
        elif self.current_mode == "draw_track":
            clicked = self.find_component_at(x_board, y_board)
            if clicked:
                if self.track_start_component is None:
                    self.track_start_component = clicked
                    self.status_bar.showMessage(f"Выбран {clicked['name']}. Выберите второй компонент")
                else:
                    if self.track_start_component["id"] != clicked["id"]:
                        self.tracks.append({
                            "from": self.track_start_component["id"],
                            "to": clicked["id"],
                            "width": 0.5
                        })
                        self.canvas.update()
                        self.show_message(f"Дорожка {self.track_start_component['name']} → {clicked['name']}")
                    self.track_start_component = None
        
        elif self.current_mode == "select":
            if event.button() == Qt.LeftButton:
                clicked = self.find_component_at(x_board, y_board)
                if clicked:
                    if event.modifiers() & Qt.ShiftModifier:
                        if clicked["id"] in self.selected_components:
                            self.selected_components.remove(clicked["id"])
                        else:
                            self.selected_components.add(clicked["id"])
                    else:
                        self.selected_components = {clicked["id"]}
                else:
                    self.selected_components.clear()
                    self.dragging = True
                    self.drag_start_pos = event.pos()
                    self.selection_rect = QRect(self.drag_start_pos, self.drag_start_pos)
                
                self.update_selection_ui()
                self.canvas.update()
    
    def canvas_mouse_move(self, event):
        if self.current_mode == "place_component":
            self.cursor_position = event.pos()
            self.canvas.update()
        elif self.current_mode == "select" and self.dragging:
            self.selection_rect = QRect(self.drag_start_pos, event.pos()).normalized()
            self.canvas.update()
    
    def canvas_mouse_release(self, event):
        if self.dragging:
            self.dragging = False
            if self.selection_rect:
                self.select_in_rect()
            self.selection_rect = None
            self.canvas.update()
    
    def select_in_rect(self):
        if not self.selection_rect:
            return
        
        selected = set()
        for comp in self.components:
            x = 50 + comp["x"] * self.scale
            y = 50 + comp["y"] * self.scale
            if self.selection_rect.contains(QPoint(int(x), int(y))):
                selected.add(comp["id"])
        
        self.selected_components = selected
        self.update_selection_ui()
    
    def place_component(self, x_board, y_board):
        """Разместить компонент на плате с проверкой ограничений"""
        # Проверка ограничения по количеству компонентов
        if len(self.components) >= self.MAX_COMPONENTS:
            QMessageBox.warning(
                self, "Ограничение",
                f"Достигнут лимит {self.MAX_COMPONENTS} компонентов\n"
                f"(учебная версия). Удалите некоторые компоненты."
            )
            return
        
        self.component_counter += 1
        comp = {
            "id": self.component_counter,
            "type": self.component_to_place["type"],
            "name": f"{self.component_to_place['type']}{self.component_counter}",
            "value": self.component_to_place["value"],
            "package": self.component_to_place["package"],
            "x": x_board,
            "y": y_board
        }
        self.components.append(comp)
        self.canvas.update()
        self.show_message(f"Добавлен {comp['name']} ({len(self.components)}/{self.MAX_COMPONENTS})")
    
    def pixel_to_board(self, x_pixel, y_pixel):
        offset_x, offset_y = 50, 50
        x = (x_pixel - offset_x) / self.scale
        y = (y_pixel - offset_y) / self.scale
        return x, y
    
    def find_component_at(self, x, y, radius=10):
        for comp in self.components:
            dist = ((comp["x"] - x) ** 2 + (comp["y"] - y) ** 2) ** 0.5
            if dist * self.scale < radius:
                return comp
        return None
    
    def clear_selection(self):
        self.selected_components.clear()
        self.update_selection_ui()
        self.canvas.update()
    
    def update_selection_ui(self):
        count = len(self.selected_components)
        self.btn_delete.setEnabled(count > 0)
        self.status_bar.showMessage(f"Выделено компонентов: {count}")
    
    def delete_selected(self):
        if not self.selected_components:
            return
        
        reply = QMessageBox.question(self, "Удаление", 
                                   f"Удалить {len(self.selected_components)} компонентов?", 
                                   QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.components = [c for c in self.components if c["id"] not in self.selected_components]
            self.clear_selection()
            self.canvas.update()
            self.show_message("Компоненты удалены")
    
    def clear_all(self):
        reply = QMessageBox.question(self, "Очистка", 
                                   "Удалить ВСЕ компоненты и дорожки?", 
                                   QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.components.clear()
            self.tracks.clear()
            self.component_counter = 0
            self.clear_selection()
            self.canvas.update()
            self.show_message("Все удалено")
    
    def check_short(self):
        """Настоящая проверка пересечений дорожек"""
        if not self.tracks:
            QMessageBox.information(self, "Проверка КЗ", 
                                  "Нет дорожек для проверки")
            return
        
        # Собираем все сегменты дорожек
        track_segments = []
        for track in self.tracks:
            from_comp = self.get_component_by_id(track["from"])
            to_comp = self.get_component_by_id(track["to"])
            if from_comp and to_comp:
                track_segments.append((
                    (from_comp["x"], from_comp["y"]),
                    (to_comp["x"], to_comp["y"])
                ))
        
        # Проверяем пересечения
        intersections = []
        for i in range(len(track_segments)):
            for j in range(i + 1, len(track_segments)):
                if self.lines_intersect(track_segments[i], track_segments[j]):
                    intersections.append((i, j))
        
        if intersections:
            msg = f"⚠️ Найдено {len(intersections)} пересечений дорожек!\n"
            for idx, (i, j) in enumerate(intersections[:3]):
                msg += f"• Дорожка {i+1} пересекается с дорожкой {j+1}\n"
            if len(intersections) > 3:
                msg += f"И еще {len(intersections) - 3} пересечений..."
            
            msg += "\n⚠️ Возможно короткое замыкание!"
            QMessageBox.warning(self, "Проверка КЗ", msg)
        else:
            QMessageBox.information(self, "Проверка КЗ", 
                                  "✅ Пересечений дорожек не обнаружено")
    
    def check_collisions(self):
        """Проверить коллизии компонентов"""
        if len(self.components) < 2:
            QMessageBox.information(self, "Проверка коллизий", 
                                  "Недостаточно компонентов для проверки")
            return
        
        collisions = []
        for i in range(len(self.components)):
            for j in range(i + 1, len(self.components)):
                comp1 = self.components[i]
                comp2 = self.components[j]
                distance = ((comp1['x'] - comp2['x']) ** 2 + 
                          (comp1['y'] - comp2['y']) ** 2) ** 0.5
                if distance < 5:  # 5 мм - минимальное расстояние
                    collisions.append((comp1, comp2, distance))
        
        if collisions:
            msg = f"Найдено {len(collisions)} коллизий (расстояние < 5 мм):\n"
            for comp1, comp2, dist in collisions[:5]:
                msg += f"• {comp1['name']} и {comp2['name']} ({dist:.1f} мм)\n"
            if len(collisions) > 5:
                msg += f"И еще {len(collisions) - 5} коллизий..."
            QMessageBox.warning(self, "Коллизии компонентов", msg)
        else:
            QMessageBox.information(self, "Проверка коллизий", 
                                  "Коллизий не обнаружено")
    
    def auto_place_components(self):
        if not self.components:
            return
        
        # Простой алгоритм авторазмещения
        spacing = 15
        x, y = 10, 10
        
        for comp in self.components:
            comp["x"] = x
            comp["y"] = y
            
            x += spacing
            if x > self.board_width - 20:
                x = 10
                y += spacing
        
        self.canvas.update()
        self.show_message("Компоненты автоматически размещены")
    
    def new_project(self):
        reply = QMessageBox.question(self, "Новый проект", 
                                   "Создать новый проект?\nНесохраненные данные будут потеряны.", 
                                   QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.components.clear()
            self.tracks.clear()
            self.component_counter = 0
            self.clear_selection()
            self.project_name = "Моя плата"
            self.canvas.update()
            self.show_message("Создан новый проект")
    
    def save_project_as(self):
        """Сохранить проект под новым именем"""
        filename, _ = QFileDialog.getSaveFileName(
            self, "Сохранить проект как",
            f"{self.project_name}_копия.json",
            "JSON файлы (*.json);;Все файлы (*)"
        )
        if filename:
            old_name = self.project_name
            self.project_name = os.path.splitext(os.path.basename(filename))[0]
            self.save_project()
            self.project_name = old_name
    
    def save_project(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Сохранить проект", 
                                                self.project_name + ".json", 
                                                "JSON файлы (*.json);;Все файлы (*)")
        if filename:
            data = {
                "project_name": self.project_name,
                "board_width": self.board_width,
                "board_height": self.board_height,
                "components": self.components,
                "tracks": self.tracks
            }
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                self.show_message("Проект сохранен")
                QMessageBox.information(self, "Успех", "Проект успешно сохранен!")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Ошибка сохранения:\n{str(e)}")
    
    def load_project(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Загрузить проект", 
                                                "", "JSON файлы (*.json);;Все файлы (*)")
        if filename:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Валидация данных
                is_valid, error_msg = self.validate_project_data(data)
                if not is_valid:
                    QMessageBox.critical(self, "Ошибка", 
                                       f"Некорректный файл проекта:\n{error_msg}")
                    return
                
                self.project_name = data.get("project_name", "Проект")
                self.board_width = data.get("board_width", 100)
                self.board_height = data.get("board_height", 80)
                self.components = data.get("components", [])
                self.tracks = data.get("tracks", [])
                
                self.board_width_spin.setValue(self.board_width)
                self.board_height_spin.setValue(self.board_height)
                
                if self.components:
                    self.component_counter = max(c["id"] for c in self.components)
                self.clear_selection()
                self.canvas.update()
                self.show_message("Проект загружен")
                QMessageBox.information(self, "Успех", "Проект успешно загружен!")
                
            except json.JSONDecodeError:
                QMessageBox.critical(self, "Ошибка", 
                                   "Файл поврежден или имеет неверный формат JSON")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Ошибка загрузки:\n{str(e)}")
    
    def validate_project_data(self, data):
        """Проверка структуры данных проекта"""
        required_fields = ["project_name", "board_width", "board_height", "components", "tracks"]
        
        for field in required_fields:
            if field not in data:
                return False, f"Отсутствует обязательное поле: '{field}'"
        
        if not isinstance(data["components"], list):
            return False, "Поле 'components' должно быть списком"
        
        if not isinstance(data["tracks"], list):
            return False, "Поле 'tracks' должно быть списком"
        
        if data["board_width"] < 20 or data["board_width"] > 500:
            return False, "Ширина платы должна быть от 20 до 500 мм"
        
        if data["board_height"] < 20 or data["board_height"] > 500:
            return False, "Высота платы должна быть от 20 до 500 мм"
        
        return True, "OK"
    
    def export_bom(self):
        if not self.components:
            QMessageBox.warning(self, "Экспорт", "Нет компонентов для экспорта")
            return
        
        filename, _ = QFileDialog.getSaveFileName(self, "Экспорт списка компонентов", 
                                                self.project_name + "_BOM.csv", 
                                                "CSV файлы (*.csv);;Текстовые файлы (*.txt)")
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write("Позиция;Обозначение;Тип;Номинал;Корпус;Количество\n")
                    
                    # Группируем компоненты
                    component_groups = {}
                    for comp in self.components:
                        key = (comp['type'], comp['value'], comp['package'])
                        if key not in component_groups:
                            component_groups[key] = {
                                'count': 0,
                                'name': comp['name'][0]
                            }
                        component_groups[key]['count'] += 1
                    
                    # Записываем сгруппированные данные
                    for i, ((comp_type, value, package), data) in enumerate(component_groups.items(), 1):
                        f.write(f"{i};{data['name']};{comp_type};{value};{package};{data['count']}\n")
                
                self.show_message("BOM экспортирован")
                QMessageBox.information(self, "Успех", "Список компонентов экспортирован!")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Ошибка экспорта:\n{str(e)}")
    
    def export_image(self):
        """Экспорт платы в изображение"""
        filename, _ = QFileDialog.getSaveFileName(
            self, "Экспорт изображения",
            f"{self.project_name}.png",
            "PNG файлы (*.png);;JPEG файлы (*.jpg);;Все файлы (*)"
        )
        if filename:
            try:
                # Создаем изображение платы
                pixmap = QPixmap(self.canvas.size())
                self.canvas.render(pixmap)
                pixmap.save(filename)
                self.show_message(f"Изображение сохранено: {filename}")
                QMessageBox.information(self, "Успех", "Изображение успешно экспортировано!")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Ошибка экспорта:\n{str(e)}")
    
    def toggle_grid(self, state):
        self.grid_visible = state == Qt.Checked
        self.canvas.update()
    
    def show_message(self, message):
        self.status_bar.showMessage("✅ " + message, 3000)
    
    def show_warning(self, title, message):
        QMessageBox.warning(self, title, message)
    
    def show_error(self, title, message):
        QMessageBox.critical(self, title, message)
    
    def keyPressEvent(self, event):
        """Обработка горячих клавиш"""
        if event.key() == Qt.Key_S:
            self.set_select_mode()
        elif event.key() == Qt.Key_T:
            self.set_track_mode()
        elif event.key() == Qt.Key_Delete:
            self.delete_selected()
        elif event.key() == Qt.Key_A and event.modifiers() & Qt.ControlModifier:
            self.selected_components = {comp["id"] for comp in self.components}
            self.update_selection_ui()
            self.canvas.update()
        elif event.key() == Qt.Key_F:
            self.search_components()
        elif event.key() == Qt.Key_S and event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            self.show_statistics_dialog()
        elif event.key() == Qt.Key_C and event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            self.run_drc_checks()
        elif event.key() == Qt.Key_P and event.modifiers() & Qt.ControlModifier:
            self.toggle_left_panel()
        elif event.key() == Qt.Key_Left and event.modifiers() & Qt.ControlModifier:
            self.scroll_left_panel(-50)
        elif event.key() == Qt.Key_Right and event.modifiers() & Qt.ControlModifier:
            self.scroll_left_panel(50)
        elif event.key() == Qt.Key_Plus and event.modifiers() & Qt.ControlModifier:
            self.zoom_in()
        elif event.key() == Qt.Key_Minus and event.modifiers() & Qt.ControlModifier:
            self.zoom_out()
        elif event.key() == Qt.Key_0 and event.modifiers() & Qt.ControlModifier:
            self.reset_zoom()
    
    def scroll_left_panel(self, delta):
        """Прокрутка боковой панели"""
        scroll_area = self.left_container.parent().parent()
        if isinstance(scroll_area, QScrollArea):
            scroll_bar = scroll_area.horizontalScrollBar()
            if scroll_bar:
                scroll_bar.setValue(scroll_bar.value() + delta)
                self.show_message(f"Прокрутка панели: {delta}px")
    
    def select_all(self):
        """Выделить все компоненты"""
        self.selected_components = {comp["id"] for comp in self.components}
        self.update_selection_ui()
        self.canvas.update()
        self.show_message(f"Выделено {len(self.selected_components)} компонентов")
    
    def get_project_statistics(self):
        """Получить статистику проекта"""
        from collections import Counter
        
        stats = {
            'total_components': len(self.components),
            'total_tracks': len(self.tracks),
            'component_types': Counter(),
            'board_coverage': 0,
            'connection_density': 0
        }
        
        # Статистика по типам компонентов
        for comp in self.components:
            stats['component_types'][comp['type']] += 1
        
        # Покрытие платы (оценка)
        if self.components:
            component_area = len(self.components) * 25
            board_area = self.board_width * self.board_height
            if board_area > 0:
                stats['board_coverage'] = (component_area / board_area) * 100
        
        # Плотность соединений
        if len(self.components) > 1:
            max_possible_connections = len(self.components) * (len(self.components) - 1) / 2
            if max_possible_connections > 0:
                stats['connection_density'] = (len(self.tracks) / max_possible_connections) * 100
        
        return stats
    
    def show_statistics_dialog(self):
        """Показать диалог статистики"""
        try:
            from dialogs import StatisticsDialog
            dialog = StatisticsDialog(self)
            dialog.exec_()
        except ImportError:
            # Если модуль не загружен, показываем простую статистику
            stats = self.get_project_statistics()
            
            msg = f"""📊 Статистика проекта: {self.project_name}
            
Общая информация:
• Размер платы: {self.board_width} × {self.board_height} мм
• Всего компонентов: {stats['total_components']}
• Всего дорожек: {stats['total_tracks']}
• Плотность размещения: {stats['board_coverage']:.1f}%

Распределение компонентов:"""
            
            for comp_type, count in stats['component_types'].items():
                percentage = (count / stats['total_components']) * 100
                msg += f"\n• {comp_type}: {count} шт. ({percentage:.1f}%)"
            
            msg += f"\n\nПлотность соединений: {stats['connection_density']:.1f}%"
            
            QMessageBox.information(self, "Статистика проекта", msg)
    
    def search_components(self):
        """Поиск компонентов"""
        try:
            from dialogs import SearchDialog
            dialog = SearchDialog(self)
            if dialog.exec_():
                search_text = dialog.get_search_text()
                search_params = dialog.get_search_params()
                
                if not search_text:
                    return
                
                results = []
                for comp in self.components:
                    found = False
                    
                    if search_params['search_names']:
                        if search_text.lower() in comp['name'].lower():
                            found = True
                    
                    if not found and search_params['search_values']:
                        if search_text.lower() in str(comp['value']).lower():
                            found = True
                    
                    if not found and search_params['search_types']:
                        if search_text.lower() == comp['type'].lower():
                            found = True
                    
                    if found:
                        results.append(comp)
                
                if results:
                    self.selected_components = {c['id'] for c in results}
                    self.update_selection_ui()
                    self.canvas.update()
                    self.show_message(f"Найдено {len(results)} компонентов")
                else:
                    QMessageBox.information(self, "Поиск", 
                                          "Компоненты не найдены")
        except ImportError:
            # Простой поиск без диалога
            search_text, ok = QInputDialog.getText(self, "Поиск", 
                                                   "Введите текст для поиска:")
            if ok and search_text:
                results = []
                for comp in self.components:
                    if (search_text.lower() in comp['name'].lower() or 
                        search_text.lower() in str(comp['value']).lower()):
                        results.append(comp)
                
                if results:
                    self.selected_components = {c['id'] for c in results}
                    self.update_selection_ui()
                    self.canvas.update()
                    self.show_message(f"Найдено {len(results)} компонентов")
                else:
                    QMessageBox.information(self, "Поиск", 
                                          "Компоненты не найдены")
    
    def show_help(self):
        """Показать руководство пользователя"""
        help_text = """PCB DESIGNER PRO - Руководство пользователя

ОСНОВНЫЕ ВОЗМОЖНОСТИ:
1. Размещение компонентов - выберите компонент и кликните на плату
2. Проведение дорожек - перейдите в режим дорожек и выберите два компонента
3. Выделение - кликните на компонент или используйте рамку выделения
4. Управление - перемещайте компоненты мышью
5. Сохранение - сохраняйте проекты в JSON формате

ПРОВЕРКИ (DRC):
• Вкладка "🔍 Проверки" - настройка правил и выполнение проверок
• Ctrl+Shift+C - выполнить все проверки
• Проверка компонентов - расстояния, границы платы
• Проверка дорожек - длина, ширина, пересечения
• Проверка КЗ - короткие замыкания
• Экспорт отчетов - сохранение результатов проверок

ГОРЯЧИЕ КЛАВИШИ:
• S - режим выбора
• T - режим дорожек
• Del - удалить выделенное
• Ctrl+A - выделить все
• Ctrl+S - сохранить
• Ctrl+O - открыть
• F - поиск компонентов
• Ctrl+Shift+S - статистика проекта
• Ctrl+Shift+C - проверки DRC
• Ctrl+P - панель управления
• Ctrl++ - увеличить масштаб
• Ctrl+- - уменьшить масштаб
• Ctrl+0 - сбросить масштаб

АВТОМАТИЧЕСКИЕ ФУНКЦИИ:
• Авторазмещение - равномерное размещение компонентов
• Проверка КЗ - проверка пересечений дорожек
• Коллизии - проверка пересечений компонентов

ЭКСПОРТ:
• BOM - список компонентов в CSV
• Изображение - плата в PNG/JPG
• Отчет DRC - результаты проверок

ОГРАНИЧЕНИЯ:
• Максимум 100 компонентов (учебная версия)
• Размер платы: 20-500 мм
"""
        QMessageBox.information(self, "Руководство пользователя", help_text)
    
    def show_about(self):
        """О программе"""
        about_text = """PCB Designer Pro v1.0

Профессиональная система проектирования печатных плат

Разработано в рамках учебного проекта
по дисциплине "Проектирование и дизайн 
информационных систем" на Python

Используемые технологии:
• Python 3.8+
• PyQt5
• JSON для хранения проектов
• Модульная система проверок DRC

Функции:
• Библиотека компонентов с прокруткой
• Проведение дорожек
• Проверка КЗ и коллизий
• Система проверок DRC
• Экспорт в различные форматы
• Ограничение 100 компонентов
• Настраиваемая боковая панель"""
        
        QMessageBox.information(self, "О программе", about_text)


# ========== ЗАПУСК ПРОГРАММЫ ==========
if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Установка стиля
    app.setStyle("Fusion")
    
    # Настройка палитры
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(240, 240, 240))
    palette.setColor(QPalette.WindowText, QColor(0, 0, 0))
    palette.setColor(QPalette.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.AlternateBase, QColor(245, 245, 245))
    palette.setColor(QPalette.ToolTipBase, QColor(255, 255, 255))
    palette.setColor(QPalette.ToolTipText, QColor(0, 0, 0))
    palette.setColor(QPalette.Text, QColor(0, 0, 0))
    palette.setColor(QPalette.Button, QColor(240, 240, 240))
    palette.setColor(QPalette.ButtonText, QColor(0, 0, 0))
    palette.setColor(QPalette.BrightText, QColor(255, 0, 0))
    palette.setColor(QPalette.Highlight, QColor(76, 163, 224))
    palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)
    
    window = PCBDesigner()
    window.show()
    
    sys.exit(app.exec_())
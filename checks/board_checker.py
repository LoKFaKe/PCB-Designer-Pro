"""
Проверка платы
"""

from .base_checker import BaseChecker, CheckResult
from typing import List, Dict, Any


class BoardChecker(BaseChecker):
    """Проверка параметров платы"""
    
    def __init__(self):
        super().__init__("Проверка платы")
        self.rules = {
            'min_width': 20.0,      # минимальная ширина платы
            'max_width': 500.0,     # максимальная ширина платы
            'min_height': 20.0,     # минимальная высота платы
            'max_height': 500.0,    # максимальная высота платы
            'max_components': 100,  # максимальное количество компонентов
            'max_tracks': 200,      # максимальное количество дорожек
        }
    
    def check(self, board_width: float, board_height: float,
              components: List[Dict[str, Any]] = None,
              tracks: List[Dict[str, Any]] = None,
              rules: Dict[str, Any] = None) -> CheckResult:
        """
        Проверить параметры платы
        
        Args:
            board_width: ширина платы
            board_height: высота платы
            components: список компонентов (опционально)
            tracks: список дорожек (опционально)
            rules: правила проверки
        """
        if rules:
            self.rules.update(rules)
        
        self.result = CheckResult(self.check_name)
        
        # Проверка размеров платы
        self.result.increment_checked()
        if board_width < self.rules['min_width']:
            self.result.add_error(
                f"Ширина платы слишком мала: {board_width:.1f}мм < {self.rules['min_width']}мм"
            )
        
        self.result.increment_checked()
        if board_width > self.rules['max_width']:
            self.result.add_error(
                f"Ширина платы слишком велика: {board_width:.1f}мм > {self.rules['max_width']}мм"
            )
        
        self.result.increment_checked()
        if board_height < self.rules['min_height']:
            self.result.add_error(
                f"Высота платы слишком мала: {board_height:.1f}мм < {self.rules['min_height']}мм"
            )
        
        self.result.increment_checked()
        if board_height > self.rules['max_height']:
            self.result.add_error(
                f"Высота платы слишком велика: {board_height:.1f}мм > {self.rules['max_height']}мм"
            )
        
        # Проверка соотношения сторон
        self.result.increment_checked()
        aspect_ratio = board_width / board_height if board_height > 0 else 0
        if aspect_ratio > 3.0 or aspect_ratio < 0.33:
            self.result.add_warning(
                f"Нестандартное соотношение сторон: {aspect_ratio:.2f} (рекомендуется 0.5-2.0)"
            )
        
        # Проверка количества компонентов
        if components is not None:
            self.result.increment_checked()
            if len(components) > self.rules['max_components']:
                self.result.add_error(
                    f"Слишком много компонентов: {len(components)} > {self.rules['max_components']}"
                )
            
            # Проверка покрытия платы компонентами
            coverage = self._calculate_coverage(components, board_width, board_height)
            if coverage > 80.0:
                self.result.add_warning(
                    f"Высокое покрытие платы: {coverage:.1f}% (рекомендуется < 80%)"
                )
        
        # Проверка количества дорожек
        if tracks is not None:
            self.result.increment_checked()
            if len(tracks) > self.rules['max_tracks']:
                self.result.add_error(
                    f"Слишком много дорожек: {len(tracks)} > {self.rules['max_tracks']}"
                )
        
        # Информационные сообщения
        self.result.add_info(f"Размер платы: {board_width:.1f} × {board_height:.1f} мм")
        self.result.add_info(f"Площадь платы: {board_width * board_height:.1f} мм²")
        
        if components:
            self.result.add_info(f"Количество компонентов: {len(components)}")
        
        if tracks:
            self.result.add_info(f"Количество дорожек: {len(tracks)}")
        
        return self.result
    
    def _calculate_coverage(self, components: List[Dict[str, Any]], 
                           board_width: float, board_height: float) -> float:
        """Рассчитать процент покрытия платы компонентами"""
        if not components:
            return 0.0
        
        # Примерная площадь одного компонента (в мм²)
        component_area = {
            'R': 16.0,   # резистор 0805: 2.0×1.25 мм
            'C': 16.0,   # конденсатор 0805
            'IC': 64.0,  # микросхема: 8×8 мм
            'D': 9.0,    # диод: 3×3 мм
            'LED': 9.0,  # светодиод
            'Q': 12.0,   # транзистор
            'MOSFET': 25.0,
            'REG': 36.0,
            'CONN': 100.0,
            'MOD': 144.0,
            'SENSOR': 100.0
        }
        
        total_component_area = 0.0
        for comp in components:
            comp_type = comp.get('type', 'UNKNOWN')
            area = component_area.get(comp_type, 25.0)  # по умолчанию 25 мм²
            total_component_area += area
        
        board_area = board_width * board_height
        if board_area == 0:
            return 0.0
        
        coverage = (total_component_area / board_area) * 100
        return min(coverage, 100.0)  # ограничиваем 100%
    
    def check_board_size(self, width: float, height: float) -> List[str]:
        """Проверить размеры платы (возвращает список ошибок)"""
        errors = []
        
        if width < self.rules['min_width']:
            errors.append(f"Ширина слишком мала: {width}мм")
        
        if width > self.rules['max_width']:
            errors.append(f"Ширина слишком велика: {width}мм")
        
        if height < self.rules['min_height']:
            errors.append(f"Высота слишком мала: {height}мм")
        
        if height > self.rules['max_height']:
            errors.append(f"Высота слишком велика: {height}мм")
        
        return errors
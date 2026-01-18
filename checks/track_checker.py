"""
Проверка дорожек
"""

from .base_checker import BaseChecker, CheckResult
from typing import List, Dict, Any, Tuple
import math


class TrackChecker(BaseChecker):
    """Проверка дорожек платы"""
    
    def __init__(self):
        super().__init__("Проверка дорожек")
        self.rules = {
            'min_width': 0.3,           # минимальная ширина дорожки (мм)
            'max_length': 100.0,         # максимальная длина дорожки (мм)
            'min_distance': 0.5,         # минимальное расстояние между дорожками
            'allow_self_connect': False, # разрешено ли соединение с самим собой
        }
    
    def check(self, tracks: List[Dict[str, Any]], 
              components: List[Dict[str, Any]],
              board_width: float, board_height: float,
              rules: Dict[str, Any] = None) -> CheckResult:
        """
        Проверить дорожки
        
        Args:
            tracks: список дорожек
            components: список компонентов (для получения координат)
            board_width: ширина платы
            board_height: высота платы
            rules: правила проверки
        """
        if rules:
            self.rules.update(rules)
        
        self.result = CheckResult(self.check_name)
        
        # Создаем словарь компонентов для быстрого доступа
        comp_dict = {comp['id']: comp for comp in components}
        
        for i, track in enumerate(tracks):
            self.result.increment_checked()
            
            from_comp = comp_dict.get(track['from'])
            to_comp = comp_dict.get(track['to'])
            
            # Проверка существования компонентов
            if not from_comp:
                self.result.add_error(f"Дорожка {i+1}: компонент 'from' (ID:{track['from']}) не найден")
                continue
            
            if not to_comp:
                self.result.add_error(f"Дорожка {i+1}: компонент 'to' (ID:{track['to']}) не найден")
                continue
            
            # Проверка соединения с самим собой
            if not self.rules['allow_self_connect'] and track['from'] == track['to']:
                self.result.add_error(f"Дорожка {i+1}: соединение компонента с самим собой")
            
            # Проверка ширины дорожки
            track_width = track.get('width', 0.5)
            if track_width < self.rules['min_width']:
                self.result.add_warning(
                    f"Дорожка {i+1} ({from_comp['name']} → {to_comp['name']}): "
                    f"ширина {track_width:.1f}мм < {self.rules['min_width']}мм"
                )
            
            # Проверка длины дорожки
            length = self.calculate_distance(
                from_comp['x'], from_comp['y'],
                to_comp['x'], to_comp['y']
            )
            
            if length > self.rules['max_length']:
                self.result.add_error(
                    f"Дорожка {i+1} ({from_comp['name']} → {to_comp['name']}): "
                    f"длина {length:.1f}мм > {self.rules['max_length']}мм"
                )
            
            # Проверка середины дорожки (находится ли в пределах платы)
            mid_x = (from_comp['x'] + to_comp['x']) / 2
            mid_y = (from_comp['y'] + to_comp['y']) / 2
            
            if not self.point_in_bounds(mid_x, mid_y, 0, 0, board_width, board_height):
                self.result.add_warning(
                    f"Дорожка {i+1}: середина выходит за пределы платы"
                )
        
        # Проверка пересечений дорожек (упрощенная)
        self._check_track_intersections(tracks, comp_dict)
        
        # Статистика
        if tracks:
            self.result.add_info(f"Всего дорожек: {len(tracks)}")
            
            # Подсчет средней длины
            total_length = 0
            for track in tracks:
                from_comp = comp_dict.get(track['from'])
                to_comp = comp_dict.get(track['to'])
                if from_comp and to_comp:
                    total_length += self.calculate_distance(
                        from_comp['x'], from_comp['y'],
                        to_comp['x'], to_comp['y']
                    )
            
            if tracks:
                avg_length = total_length / len(tracks)
                self.result.add_info(f"Средняя длина дорожки: {avg_length:.1f}мм")
        
        return self.result
    
    def _check_track_intersections(self, tracks: List[Dict[str, Any]], 
                                  comp_dict: Dict[int, Dict[str, Any]]):
        """Проверить пересечения дорожек"""
        # Преобразуем дорожки в отрезки
        segments = []
        for track in tracks:
            from_comp = comp_dict.get(track['from'])
            to_comp = comp_dict.get(track['to'])
            if from_comp and to_comp:
                segments.append((
                    (from_comp['x'], from_comp['y']),
                    (to_comp['x'], to_comp['y'])
                ))
        
        # Проверяем все пары отрезков на пересечение
        intersections = []
        for i in range(len(segments)):
            for j in range(i + 1, len(segments)):
                if self._segments_intersect(segments[i], segments[j]):
                    intersections.append((i, j))
        
        if intersections:
            for i, j in intersections[:5]:  # Показываем первые 5 пересечений
                self.result.add_error(
                    f"Пересечение дорожки {i+1} с дорожкой {j+1}"
                )
            
            if len(intersections) > 5:
                self.result.add_error(
                    f"... и еще {len(intersections) - 5} пересечений"
                )
    
    def _segments_intersect(self, seg1: Tuple[Tuple[float, float], Tuple[float, float]], 
                           seg2: Tuple[Tuple[float, float], Tuple[float, float]]) -> bool:
        """Проверить пересечение двух отрезков"""
        (x1, y1), (x2, y2) = seg1
        (x3, y3), (x4, y4) = seg2
        
        def ccw(ax, ay, bx, by, cx, cy):
            return (cy - ay) * (bx - ax) > (by - ay) * (cx - ax)
        
        return ccw(x1, y1, x3, y3, x4, y4) != ccw(x2, y2, x3, y3, x4, y4) and \
               ccw(x1, y1, x2, y2, x3, y3) != ccw(x1, y1, x2, y2, x4, y4)
    
    def calculate_track_length(self, track: Dict[str, Any], 
                              comp_dict: Dict[int, Dict[str, Any]]) -> float:
        """Рассчитать длину дорожки"""
        from_comp = comp_dict.get(track['from'])
        to_comp = comp_dict.get(track['to'])
        
        if from_comp and to_comp:
            return self.calculate_distance(
                from_comp['x'], from_comp['y'],
                to_comp['x'], to_comp['y']
            )
        
        return 0.0
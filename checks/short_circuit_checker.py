"""
Проверка коротких замыканий
"""

from .base_checker import BaseChecker, CheckResult
from typing import List, Dict, Any, Tuple, Set
import math


class ShortCircuitChecker(BaseChecker):
    """Проверка коротких замыканий"""
    
    def __init__(self):
        super().__init__("Проверка коротких замыканий")
        self.rules = {
            'min_distance': 0.3,      # минимальное расстояние между элементами
            'check_components': True,  # проверять компоненты на КЗ
            'check_tracks': True,      # проверять дорожки на КЗ
            'allow_crossing': False,   # разрешено ли пересечение дорожек
        }
    
    def check(self, components: List[Dict[str, Any]], 
              tracks: List[Dict[str, Any]],
              board_width: float, board_height: float,
              rules: Dict[str, Any] = None) -> CheckResult:
        """
        Проверить короткие замыкания
        
        Args:
            components: список компонентов
            tracks: список дорожек
            board_width: ширина платы
            board_height: высота платы
            rules: правила проверки
        """
        if rules:
            self.rules.update(rules)
        
        self.result = CheckResult(self.check_name)
        
        # Создаем словарь компонентов
        comp_dict = {comp['id']: comp for comp in components}
        
        # Проверка пересечения дорожек
        if self.rules['check_tracks'] and tracks:
            self._check_track_intersections(tracks, comp_dict)
        
        # Проверка расстояния между дорожками и компонентами
        if self.rules['check_components'] and tracks and components:
            self._check_track_component_distance(tracks, comp_dict)
        
        # Проверка расстояния между компонентами (если они не соединены дорожками)
        if self.rules['check_components'] and components:
            self._check_component_distances(components, tracks)
        
        # Проверка изолированных компонентов
        self._check_isolated_components(components, tracks)
        
        # Статистика
        total_elements = len(components) + len(tracks)
        self.result.add_info(f"Всего элементов: {total_elements}")
        self.result.add_info(f"Компонентов: {len(components)}")
        self.result.add_info(f"Дорожек: {len(tracks)}")
        
        return self.result
    
    def _check_track_intersections(self, tracks: List[Dict[str, Any]], 
                                  comp_dict: Dict[int, Dict[str, Any]]):
        """Проверить пересечение дорожек"""
        # Преобразуем дорожки в отрезки
        segments = []
        segment_info = []  # храним информацию о дорожках
        
        for i, track in enumerate(tracks):
            from_comp = comp_dict.get(track['from'])
            to_comp = comp_dict.get(track['to'])
            
            if from_comp and to_comp:
                segments.append((
                    (from_comp['x'], from_comp['y']),
                    (to_comp['x'], to_comp['y'])
                ))
                segment_info.append({
                    'index': i,
                    'from_name': from_comp['name'],
                    'to_name': to_comp['name']
                })
        
        # Проверяем все пары отрезков
        intersections = []
        for i in range(len(segments)):
            for j in range(i + 1, len(segments)):
                if self._segments_intersect(segments[i], segments[j]):
                    info1 = segment_info[i]
                    info2 = segment_info[j]
                    
                    intersections.append((
                        info1['index'], info1['from_name'], info1['to_name'],
                        info2['index'], info2['from_name'], info2['to_name']
                    ))
        
        # Добавляем ошибки
        for i, (idx1, from1, to1, idx2, from2, to2) in enumerate(intersections[:10]):  # первые 10
            if not self.rules['allow_crossing']:
                self.result.add_error(
                    f"Пересечение дорожек {idx1+1} ({from1}→{to1}) "
                    f"и {idx2+1} ({from2}→{to2})"
                )
            else:
                self.result.add_warning(
                    f"Пересечение дорожек {idx1+1} и {idx2+1} (разрешено правилами)"
                )
        
        if len(intersections) > 10:
            self.result.add_warning(f"... и еще {len(intersections) - 10} пересечений")
        
        self.result.add_info(f"Найдено пересечений: {len(intersections)}")
    
    def _check_track_component_distance(self, tracks: List[Dict[str, Any]], 
                                       comp_dict: Dict[int, Dict[str, Any]]):
        """Проверить расстояние между дорожками и компонентами"""
        for i, track in enumerate(tracks):
            from_comp = comp_dict.get(track['from'])
            to_comp = comp_dict.get(track['to'])
            
            if not from_comp or not to_comp:
                continue
            
            # Координаты отрезка дорожки
            x1, y1 = from_comp['x'], from_comp['y']
            x2, y2 = to_comp['x'], to_comp['y']
            
            # Проверяем расстояние до всех компонентов (кроме тех, что соединены этой дорожкой)
            for comp_id, component in comp_dict.items():
                if comp_id in [track['from'], track['to']]:
                    continue  # пропускаем компоненты, соединенные этой дорожкой
                
                # Расстояние от точки до отрезка
                distance = self._point_to_segment_distance(
                    component['x'], component['y'],
                    x1, y1, x2, y2
                )
                
                if distance < self.rules['min_distance']:
                    self.result.add_warning(
                        f"Дорожка {i+1} слишком близко к компоненту {component['name']}: "
                        f"{distance:.2f}мм < {self.rules['min_distance']}мм"
                    )
    
    def _check_component_distances(self, components: List[Dict[str, Any]], 
                                  tracks: List[Dict[str, Any]]):
        """Проверить расстояние между компонентами, которые не соединены дорожками"""
        # Находим все соединенные пары компонентов
        connected_pairs = set()
        for track in tracks:
            if track['from'] != track['to']:  # исключаем самосоединения
                pair = tuple(sorted([track['from'], track['to']]))
                connected_pairs.add(pair)
        
        # Проверяем расстояния между несоединенными компонентами
        for i in range(len(components)):
            for j in range(i + 1, len(components)):
                comp1 = components[i]
                comp2 = components[j]
                
                # Пропускаем, если компоненты соединены
                pair = tuple(sorted([comp1['id'], comp2['id']]))
                if pair in connected_pairs:
                    continue
                
                distance = self.calculate_distance(
                    comp1['x'], comp1['y'],
                    comp2['x'], comp2['y']
                )
                
                if distance < self.rules['min_distance'] * 2:  # более строгое требование
                    self.result.add_warning(
                        f"{comp1['name']} и {comp2['name']} близко, но не соединены: "
                        f"{distance:.2f}мм"
                    )
    
    def _check_isolated_components(self, components: List[Dict[str, Any]], 
                                  tracks: List[Dict[str, Any]]):
        """Проверить изолированные компоненты"""
        # Находим все соединенные компоненты
        connected_ids = set()
        for track in tracks:
            connected_ids.add(track['from'])
            connected_ids.add(track['to'])
        
        # Проверяем изолированные компоненты
        isolated = []
        for comp in components:
            if comp['id'] not in connected_ids:
                isolated.append(comp['name'])
        
        if isolated:
            isolated_list = ", ".join(isolated[:5])  # первые 5
            if len(isolated) > 5:
                isolated_list += f" и еще {len(isolated) - 5}"
            
            self.result.add_warning(f"Изолированные компоненты: {isolated_list}")
    
    def _segments_intersect(self, seg1: Tuple[Tuple[float, float], Tuple[float, float]], 
                           seg2: Tuple[Tuple[float, float], Tuple[float, float]]) -> bool:
        """Проверить пересечение двух отрезков"""
        (x1, y1), (x2, y2) = seg1
        (x3, y3), (x4, y4) = seg2
        
        def ccw(ax, ay, bx, by, cx, cy):
            return (cy - ay) * (bx - ax) > (by - ay) * (cx - ax)
        
        return ccw(x1, y1, x3, y3, x4, y4) != ccw(x2, y2, x3, y3, x4, y4) and \
               ccw(x1, y1, x2, y2, x3, y3) != ccw(x1, y1, x2, y2, x4, y4)
    
    def _point_to_segment_distance(self, px: float, py: float, 
                                  x1: float, y1: float, 
                                  x2: float, y2: float) -> float:
        """Расстояние от точки до отрезка"""
        # Векторы
        A = px - x1
        B = py - y1
        C = x2 - x1
        D = y2 - y1
        
        dot = A * C + B * D
        len_sq = C * C + D * D
        
        if len_sq == 0:
            return self.calculate_distance(px, py, x1, y1)
        
        param = dot / len_sq
        
        if param < 0:
            xx, yy = x1, y1
        elif param > 1:
            xx, yy = x2, y2
        else:
            xx = x1 + param * C
            yy = y1 + param * D
        
        dx = px - xx
        dy = py - yy
        
        return math.sqrt(dx * dx + dy * dy)
"""
Геометрические утилиты для PCB Designer
"""

import math

def distance_between_points(p1, p2):
    """Расстояние между двумя точками"""
    return math.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)

def point_in_rect(point, rect):
    """Проверка, находится ли точка в прямоугольнике"""
    px, py = point
    (x1, y1), (x2, y2) = rect
    return min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2)

def line_length(line):
    """Длина отрезка"""
    (x1, y1), (x2, y2) = line
    return distance_between_points((x1, y1), (x2, y2))

def get_component_bounds(component, padding=5):
    """Получить границы компонента с отступом"""
    # Для учебных целей - все компоненты квадратные
    size = {
        'R': 10, 'C': 10, 'D': 8, 'LED': 8,
        'IC': 15, 'Q': 12, 'MOSFET': 14,
        'CONN': 20, 'MOD': 25, 'SENSOR': 20,
        'REG': 14
    }.get(component['type'], 12)
    
    half_size = size / 2 + padding
    x, y = component['x'], component['y']
    
    return {
        'x1': x - half_size,
        'y1': y - half_size,
        'x2': x + half_size,
        'y2': y + half_size
    }
"""
Проверка компонентов
"""

from .base_checker import BaseChecker, CheckResult
from typing import List, Dict, Any


class ComponentChecker(BaseChecker):
    """Проверка компонентов платы"""
    
    def __init__(self):
        super().__init__("Проверка компонентов")
        self.rules = {
            'min_distance': 1.0,      # минимальное расстояние между компонентами
            'min_edge_distance': 2.0,  # минимальное расстояние до края платы
            'allow_overlap': False,    # разрешено ли перекрытие
        }
    
    def check(self, components: List[Dict[str, Any]], 
              board_width: float, board_height: float,
              rules: Dict[str, Any] = None) -> CheckResult:
        """
        Проверить компоненты
        
        Args:
            components: список компонентов
            board_width: ширина платы
            board_height: высота платы
            rules: правила проверки (если None, используются стандартные)
        """
        if rules:
            self.rules.update(rules)
        
        self.result = CheckResult(self.check_name)
        
        # Проверяем каждый компонент
        for i, comp in enumerate(components):
            self.result.increment_checked()
            
            # Проверка выхода за границы платы
            if not (0 <= comp['x'] <= board_width and 0 <= comp['y'] <= board_height):
                self.result.add_error(
                    f"{comp['name']} (ID:{comp['id']}) выходит за границы платы: "
                    f"X={comp['x']:.1f}мм, Y={comp['y']:.1f}мм"
                )
            
            # Проверка расстояния до края платы
            edge_distances = [
                comp['x'],                          # до левого края
                board_width - comp['x'],            # до правого края
                comp['y'],                          # до верхнего края
                board_height - comp['y']            # до нижнего края
            ]
            
            min_edge_distance = min(edge_distances)
            if min_edge_distance < self.rules['min_edge_distance']:
                edge_name = ['левого', 'правого', 'верхнего', 'нижнего'][edge_distances.index(min_edge_distance)]
                self.result.add_warning(
                    f"{comp['name']} слишком близко к {edge_name} краю: "
                    f"{min_edge_distance:.1f}мм < {self.rules['min_edge_distance']}мм"
                )
        
        # Проверка расстояний между компонентами
        if not self.rules['allow_overlap']:
            for i in range(len(components)):
                for j in range(i + 1, len(components)):
                    comp1 = components[i]
                    comp2 = components[j]
                    
                    distance = self.calculate_distance(
                        comp1['x'], comp1['y'],
                        comp2['x'], comp2['y']
                    )
                    
                    if distance < self.rules['min_distance']:
                        self.result.add_error(
                            f"{comp1['name']} и {comp2['name']} слишком близко: "
                            f"{distance:.1f}мм < {self.rules['min_distance']}мм"
                        )
        
        # Информация о количестве компонентов
        if components:
            self.result.add_info(f"Всего компонентов: {len(components)}")
            
            # Статистика по типам компонентов
            type_count = {}
            for comp in components:
                comp_type = comp.get('type', 'UNKNOWN')
                type_count[comp_type] = type_count.get(comp_type, 0) + 1
            
            for comp_type, count in type_count.items():
                self.result.add_info(f"{comp_type}: {count} шт.")
        
        return self.result
    
    def check_single_component(self, component: Dict[str, Any], 
                              board_width: float, board_height: float) -> List[str]:
        """Проверить один компонент (возвращает список ошибок)"""
        errors = []
        
        # Проверка границ
        if not (0 <= component['x'] <= board_width):
            errors.append(f"Координата X={component['x']:.1f}мм выходит за границы платы (0-{board_width}мм)")
        
        if not (0 <= component['y'] <= board_height):
            errors.append(f"Координата Y={component['y']:.1f}мм выходит за границы платы (0-{board_height}мм)")
        
        # Проверка расстояния до края
        edge_distances = [
            component['x'],
            board_width - component['x'],
            component['y'],
            board_height - component['y']
        ]
        
        min_edge_distance = min(edge_distances)
        if min_edge_distance < self.rules['min_edge_distance']:
            edge_name = ['левого', 'правого', 'верхнего', 'нижнего'][edge_distances.index(min_edge_distance)]
            errors.append(f"Слишком близко к {edge_name} краю: {min_edge_distance:.1f}мм")
        
        return errors
    
    def check_component_placement(self, new_component: Dict[str, Any],
                                 existing_components: List[Dict[str, Any]]) -> List[str]:
        """Проверить размещение нового компонента относительно существующих"""
        errors = []
        
        for existing in existing_components:
            distance = self.calculate_distance(
                new_component['x'], new_component['y'],
                existing['x'], existing['y']
            )
            
            if distance < self.rules['min_distance']:
                errors.append(
                    f"Слишком близко к {existing['name']}: "
                    f"{distance:.1f}мм < {self.rules['min_distance']}мм"
                )
        
        return errors
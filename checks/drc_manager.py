"""
Менеджер проверок DRC
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from .component_checker import ComponentChecker
from .track_checker import TrackChecker
from .board_checker import BoardChecker
from .short_circuit_checker import ShortCircuitChecker


class DRCManger:
    """Менеджер для выполнения всех проверок DRC"""
    
    def __init__(self):
        self.checkers = {
            'components': ComponentChecker(),
            'tracks': TrackChecker(),
            'board': BoardChecker(),
            'short_circuit': ShortCircuitChecker()
        }
        
        self.check_history: List[Dict[str, Any]] = []
        self.drc_rules = self._get_default_rules()
    
    def _get_default_rules(self) -> Dict[str, Dict[str, Any]]:
        """Получить правила по умолчанию для всех проверок"""
        return {
            'components': {
                'min_distance': 1.0,
                'min_edge_distance': 2.0,
                'allow_overlap': False,
            },
            'tracks': {
                'min_width': 0.3,
                'max_length': 100.0,
                'min_distance': 0.5,
                'allow_self_connect': False,
            },
            'board': {
                'min_width': 20.0,
                'max_width': 500.0,
                'min_height': 20.0,
                'max_height': 500.0,
                'max_components': 100,
                'max_tracks': 200,
            },
            'short_circuit': {
                'min_distance': 0.3,
                'check_components': True,
                'check_tracks': True,
                'allow_crossing': False,
            }
        }
    
    def run_all_checks(self, 
                       components: List[Dict[str, Any]],
                       tracks: List[Dict[str, Any]],
                       board_width: float,
                       board_height: float,
                       custom_rules: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        Выполнить все проверки
        
        Returns:
            Словарь с результатами всех проверок
        """
        # Обновляем правила, если переданы кастомные
        if custom_rules:
            for checker_name, rules in custom_rules.items():
                if checker_name in self.drc_rules:
                    self.drc_rules[checker_name].update(rules)
        
        results = {
            'timestamp': datetime.now().isoformat(),
            'total_checks': 0,
            'total_errors': 0,
            'total_warnings': 0,
            'checks': {},
            'status': 'PASSED'
        }
        
        # Выполняем проверку платы
        board_result = self.checkers['board'].check(
            board_width, board_height, components, tracks,
            self.drc_rules['board']
        )
        board_summary = board_result.get_summary()
        results['checks']['board'] = board_summary
        
        # Выполняем проверку компонентов
        component_result = self.checkers['components'].check(
            components, board_width, board_height,
            self.drc_rules['components']
        )
        component_summary = component_result.get_summary()
        results['checks']['components'] = component_summary
        
        # Выполняем проверку дорожек
        track_result = self.checkers['tracks'].check(
            tracks, components, board_width, board_height,
            self.drc_rules['tracks']
        )
        track_summary = track_result.get_summary()
        results['checks']['tracks'] = track_summary
        
        # Выполняем проверку коротких замыканий
        short_result = self.checkers['short_circuit'].check(
            components, tracks, board_width, board_height,
            self.drc_rules['short_circuit']
        )
        short_summary = short_result.get_summary()
        results['checks']['short_circuit'] = short_summary
        
        # Подсчитываем итоги
        for checker_name, summary in results['checks'].items():
            results['total_checks'] += summary['total']
            results['total_errors'] += summary['errors']
            results['total_warnings'] += summary['warnings']
        
        # Определяем общий статус
        if results['total_errors'] > 0:
            results['status'] = 'FAILED'
        elif results['total_warnings'] > 0:
            results['status'] = 'WARNING'
        else:
            results['status'] = 'PASSED'
        
        # Добавляем в историю
        self._add_to_history(results)
        
        return results
    
    def run_single_check(self, 
                         checker_name: str,
                         components: List[Dict[str, Any]],
                         tracks: List[Dict[str, Any]],
                         board_width: float,
                         board_height: float,
                         custom_rules: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Выполнить одну проверку"""
        if checker_name not in self.checkers:
            raise ValueError(f"Проверка '{checker_name}' не найдена")
        
        rules = self.drc_rules.get(checker_name, {})
        if custom_rules:
            rules.update(custom_rules)
        
        if checker_name == 'board':
            result = self.checkers[checker_name].check(
                board_width, board_height, components, tracks, rules
            )
        elif checker_name == 'components':
            result = self.checkers[checker_name].check(
                components, board_width, board_height, rules
            )
        elif checker_name == 'tracks':
            result = self.checkers[checker_name].check(
                tracks, components, board_width, board_height, rules
            )
        elif checker_name == 'short_circuit':
            result = self.checkers[checker_name].check(
                components, tracks, board_width, board_height, rules
            )
        else:
            raise ValueError(f"Неподдерживаемая проверка: {checker_name}")
        
        summary = result.get_summary()
        
        # Добавляем в историю
        history_entry = {
            'timestamp': datetime.now().isoformat(),
            'checker': checker_name,
            'result': summary
        }
        self.check_history.append(history_entry)
        
        return summary
    
    def _add_to_history(self, results: Dict[str, Any]):
        """Добавить результаты в историю"""
        history_entry = {
            'timestamp': results['timestamp'],
            'results': results,
            'summary': {
                'status': results['status'],
                'errors': results['total_errors'],
                'warnings': results['total_warnings']
            }
        }
        self.check_history.append(history_entry)
        
        # Ограничиваем историю последними 50 записями
        if len(self.check_history) > 50:
            self.check_history = self.check_history[-50:]
    
    def get_check_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить историю проверок"""
        return self.check_history[-limit:] if self.check_history else []
    
    def clear_history(self):
        """Очистить историю проверок"""
        self.check_history.clear()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Получить статистику по всем проверкам"""
        if not self.check_history:
            return {
                'total_runs': 0,
                'last_status': 'NO_DATA',
                'average_errors': 0,
                'average_warnings': 0
            }
        
        total_runs = len(self.check_history)
        total_errors = 0
        total_warnings = 0
        
        for entry in self.check_history:
            if 'results' in entry:
                total_errors += entry['results']['total_errors']
                total_warnings += entry['results']['total_warnings']
        
        return {
            'total_runs': total_runs,
            'last_status': self.check_history[-1]['summary']['status'] if self.check_history else 'NO_DATA',
            'average_errors': total_errors / total_runs if total_runs > 0 else 0,
            'average_warnings': total_warnings / total_runs if total_runs > 0 else 0,
            'last_run': self.check_history[-1]['timestamp'] if self.check_history else None
        }
    
    def generate_report(self, results: Dict[str, Any]) -> str:
        """Сгенерировать текстовый отчет"""
        report = []
        report.append("=" * 60)
        report.append("PCB DESIGNER PRO - ОТЧЕТ ПРОВЕРОК DRC")
        report.append("=" * 60)
        report.append(f"Дата проверки: {datetime.fromisoformat(results['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"Общий статус: {results['status']}")
        report.append(f"Всего проверок: {results['total_checks']}")
        report.append(f"Ошибок: {results['total_errors']}")
        report.append(f"Предупреждений: {results['total_warnings']}")
        report.append("")
        
        for checker_name, summary in results['checks'].items():
            report.append(f"[{checker_name.upper()}]")
            report.append(f"  Статус: {summary['status']}")
            report.append(f"  Проверено: {summary['total']}")
            report.append(f"  Ошибок: {summary['errors']}")
            report.append(f"  Предупреждений: {summary['warnings']}")
            
            if summary['error_list']:
                report.append("  Ошибки:")
                for error in summary['error_list'][:3]:  # первые 3 ошибки
                    report.append(f"    • {error}")
                if len(summary['error_list']) > 3:
                    report.append(f"    • ... и еще {len(summary['error_list']) - 3} ошибок")
            
            report.append("")
        
        report.append("=" * 60)
        
        return "\n".join(report)
    
    def export_report(self, results: Dict[str, Any], filename: str):
        """Экспортировать отчет в файл"""
        report = self.generate_report(results)
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report)
            return True, "Отчет успешно сохранен"
        except Exception as e:
            return False, f"Ошибка сохранения отчета: {str(e)}"
"""
VPN Server для управления серверами в Германии
Опытная реализация с поддержкой множественных серверов
"""

import json
import logging
import socket
import threading
import time
from typing import Dict, List, Optional
from datetime import datetime
import psutil

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VPNServerManager:
    """Менеджер для управления VPN серверами"""
    
    def __init__(self, config_path: str = "config.json"):
        """Инициализация менеджера серверов"""
        self.config_path = config_path
        self.config = self._load_config()
        self.servers_status: Dict[str, Dict] = {}
        self.monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
    def _load_config(self) -> Dict:
        """Загрузка конфигурации"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"Конфигурационный файл {self.config_path} не найден")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка парсинга конфигурации: {e}")
            return {}
    
    def get_server_info(self, region: str = "germany") -> List[Dict]:
        """Получение информации о серверах"""
        servers = self.config.get("vpn", {}).get("servers", {}).get(region, [])
        return servers
    
    def check_server_health(self, server: Dict) -> Dict:
        """Проверка здоровья сервера"""
        ip = server.get("ip")
        port = server.get("port", 51820)
        
        health_status = {
            "server": server["name"],
            "ip": ip,
            "status": "unknown",
            "latency": None,
            "uptime": None,
            "load": None,
            "connections": 0,
            "last_check": datetime.now().isoformat()
        }
        
        try:
            # Проверка доступности порта
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((ip, port))
            sock.close()
            
            if result == 0:
                health_status["status"] = "online"
                health_status["latency"] = self._measure_latency(ip)
            else:
                health_status["status"] = "offline"
                
        except Exception as e:
            logger.warning(f"Ошибка проверки сервера {server['name']}: {e}")
            health_status["status"] = "error"
        
        return health_status
    
    def _measure_latency(self, ip: str) -> float:
        """Измерение задержки до сервера"""
        try:
            start = time.time()
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            sock.connect((ip, 51820))
            sock.close()
            return (time.time() - start) * 1000
        except:
            return None
    
    def get_system_stats(self) -> Dict:
        """Получение статистики системы"""
        return {
            "cpu_percent": psutil.cpu_percent(interval=1),
            "memory_percent": psutil.virtual_memory().percent,
            "disk_percent": psutil.disk_usage('/').percent,
            "network_sent": psutil.net_io_counters().bytes_sent,
            "network_recv": psutil.net_io_counters().bytes_recv
        }
    
    def start_monitoring(self, interval: int = 60):
        """Запуск мониторинга серверов"""
        if self.monitoring:
            logger.warning("Мониторинг уже запущен")
            return
        
        self.monitoring = True
        
        def monitor_loop():
            while self.monitoring:
                try:
                    servers = self.get_server_info("germany")
                    for server in servers:
                        status = self.check_server_health(server)
                        self.servers_status[server["name"]] = status
                        logger.info(f"Сервер {server['name']}: {status['status']} "
                                  f"(latency: {status.get('latency', 'N/A')}ms)")
                    time.sleep(interval)
                except Exception as e:
                    logger.error(f"Ошибка мониторинга: {e}")
                    time.sleep(interval)
        
        self.monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("Мониторинг серверов запущен")
    
    def stop_monitoring(self):
        """Остановка мониторинга"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("Мониторинг серверов остановлен")
    
    def get_all_servers_status(self) -> Dict:
        """Получение статуса всех серверов"""
        if not self.servers_status:
            # Первичная проверка
            servers = self.get_server_info("germany")
            for server in servers:
                status = self.check_server_health(server)
                self.servers_status[server["name"]] = status
        
        return {
            "servers": self.servers_status,
            "system": self.get_system_stats(),
            "timestamp": datetime.now().isoformat()
        }
    
    def get_best_server(self) -> Optional[Dict]:
        """Получение лучшего сервера на основе статуса"""
        if not self.servers_status:
            self.get_all_servers_status()
        
        best_server = None
        best_score = float('inf')
        
        for server_name, status in self.servers_status.items():
            if status["status"] == "online":
                # Оценка сервера (чем меньше, тем лучше)
                latency = status.get("latency") or 999
                load = status.get("load") or 0
                connections = status.get("connections", 0)
                
                score = latency + (load * 10) + (connections * 5)
                
                if score < best_score:
                    best_score = score
                    best_server = status
        
        return best_server


class VPNAPI:
    """REST API для управления VPN серверами"""
    
    def __init__(self, manager: VPNServerManager):
        """Инициализация API"""
        self.manager = manager
    
    def get_status_endpoint(self) -> Dict:
        """Эндпоинт статуса"""
        return self.manager.get_all_servers_status()
    
    def get_servers_endpoint(self) -> Dict:
        """Эндпоинт списка серверов"""
        return {
            "servers": self.manager.get_server_info("germany"),
            "region": "germany"
        }
    
    def get_best_server_endpoint(self) -> Dict:
        """Эндпоинт лучшего сервера"""
        best = self.manager.get_best_server()
        if best:
            return {"server": best, "recommended": True}
        return {"server": None, "recommended": False}


def main():
    """Главная функция сервера"""
    print("=" * 60)
    print("VPN Server Manager для Германии")
    print("=" * 60)
    print()
    
    manager = VPNServerManager()
    api = VPNAPI(manager)
    
    # Запуск мониторинга
    manager.start_monitoring(interval=30)
    
    try:
        while True:
            print("\nВыберите действие:")
            print("1. Статус всех серверов")
            print("2. Лучший сервер")
            print("3. Статистика системы")
            print("4. Список серверов")
            print("5. Выход")
            
            choice = input("\nВаш выбор: ").strip()
            
            if choice == "1":
                status = api.get_status_endpoint()
                print("\nСтатус серверов:")
                for server_name, server_status in status["servers"].items():
                    print(f"\n{server_name}:")
                    print(f"  Статус: {server_status['status']}")
                    print(f"  IP: {server_status['ip']}")
                    if server_status.get('latency'):
                        print(f"  Задержка: {server_status['latency']:.2f}ms")
                    print(f"  Последняя проверка: {server_status['last_check']}")
            
            elif choice == "2":
                best = api.get_best_server_endpoint()
                if best["recommended"]:
                    print(f"\nРекомендуемый сервер: {best['server']['server']}")
                    print(f"IP: {best['server']['ip']}")
                    print(f"Задержка: {best['server'].get('latency', 'N/A')}ms")
                else:
                    print("\nНет доступных серверов")
            
            elif choice == "3":
                stats = manager.get_system_stats()
                print("\nСтатистика системы:")
                print(f"  CPU: {stats['cpu_percent']:.1f}%")
                print(f"  Память: {stats['memory_percent']:.1f}%")
                print(f"  Диск: {stats['disk_percent']:.1f}%")
                print(f"  Сеть (отправлено): {stats['network_sent'] / 1024 / 1024:.2f} MB")
                print(f"  Сеть (получено): {stats['network_recv'] / 1024 / 1024:.2f} MB")
            
            elif choice == "4":
                servers = api.get_servers_endpoint()
                print(f"\nСерверы в регионе {servers['region']}:")
                for server in servers["servers"]:
                    print(f"  - {server['name']}: {server['ip']}:{server['port']}")
            
            elif choice == "5":
                manager.stop_monitoring()
                print("Выход...")
                break
            
            else:
                print("Неверный выбор")
                
    except KeyboardInterrupt:
        manager.stop_monitoring()
        print("\nОстановка...")


if __name__ == "__main__":
    main()


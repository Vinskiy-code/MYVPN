"""
Мониторинг VPN соединений и статистики
"""

import json
import time
import logging
import requests
from datetime import datetime
from typing import Dict, Optional
import psutil

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VPNMonitor:
    """Мониторинг VPN соединений"""
    
    def __init__(self):
        """Инициализация мониторинга"""
        self.start_time = datetime.now()
        self.stats = {
            "bytes_sent": 0,
            "bytes_received": 0,
            "connection_time": None,
            "disconnections": 0,
            "reconnections": 0
        }
    
    def get_public_ip(self) -> Optional[str]:
        """Получение публичного IP адреса"""
        try:
            services = [
                "https://api.ipify.org?format=json",
                "https://ifconfig.me/ip",
                "https://icanhazip.com"
            ]
            
            for service in services:
                try:
                    response = requests.get(service, timeout=5)
                    if response.status_code == 200:
                        if 'json' in service:
                            return response.json().get('ip')
                        return response.text.strip()
                except:
                    continue
            
            return None
        except Exception as e:
            logger.error(f"Ошибка получения IP: {e}")
            return None
    
    def check_vpn_connection(self) -> Dict:
        """Проверка VPN соединения"""
        try:
            # Проверка наличия интерфейса WireGuard
            interfaces = psutil.net_if_addrs()
            wg_interface_found = any('wg' in iface.lower() for iface in interfaces.keys())
            
            # Получение сетевой статистики
            net_io = psutil.net_io_counters()
            
            # Проверка DNS утечек (упрощенная)
            public_ip = self.get_public_ip()
            
            return {
                "connected": wg_interface_found,
                "public_ip": public_ip,
                "bytes_sent": net_io.bytes_sent,
                "bytes_received": net_io.bytes_recv,
                "packets_sent": net_io.packets_sent,
                "packets_received": net_io.packets_recv,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Ошибка проверки соединения: {e}")
            return {
                "connected": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def get_network_stats(self) -> Dict:
        """Получение сетевой статистики"""
        try:
            net_io = psutil.net_io_counters()
            return {
                "bytes_sent": net_io.bytes_sent,
                "bytes_received": net_io.bytes_recv,
                "packets_sent": net_io.packets_sent,
                "packets_received": net_io.packets_recv,
                "errors_in": net_io.errin,
                "errors_out": net_io.errout,
                "drops_in": net_io.dropin,
                "drops_out": net_io.dropout
            }
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def monitor_continuously(self, interval: int = 10):
        """Непрерывный мониторинг"""
        print("Запуск мониторинга VPN...")
        print("Нажмите Ctrl+C для остановки\n")
        
        try:
            while True:
                status = self.check_vpn_connection()
                network_stats = self.get_network_stats()
                
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Статус VPN:")
                print(f"  Подключено: {'Да' if status.get('connected') else 'Нет'}")
                if status.get('public_ip'):
                    print(f"  Публичный IP: {status['public_ip']}")
                
                if network_stats:
                    print(f"\n  Сетевая статистика:")
                    print(f"    Отправлено: {network_stats['bytes_sent'] / 1024 / 1024:.2f} MB")
                    print(f"    Получено: {network_stats['bytes_received'] / 1024 / 1024:.2f} MB")
                    print(f"    Пакетов отправлено: {network_stats['packets_sent']}")
                    print(f"    Пакетов получено: {network_stats['packets_received']}")
                
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print("\n\nМониторинг остановлен")
    
    def test_connection_speed(self) -> Dict:
        """Тест скорости соединения"""
        print("Тестирование скорости соединения...")
        
        try:
            # Простой тест загрузки
            start_time = time.time()
            response = requests.get("https://www.google.com", timeout=10)
            download_time = time.time() - start_time
            
            # Простой тест задержки
            latency_times = []
            for _ in range(5):
                start = time.time()
                requests.get("https://www.google.com", timeout=5)
                latency_times.append((time.time() - start) * 1000)
            
            avg_latency = sum(latency_times) / len(latency_times)
            
            return {
                "download_time": download_time,
                "average_latency": avg_latency,
                "status_code": response.status_code,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Ошибка теста скорости: {e}")
            return {"error": str(e)}


def main():
    """Главная функция"""
    print("=" * 60)
    print("VPN Monitor для Германии")
    print("=" * 60)
    print()
    
    monitor = VPNMonitor()
    
    while True:
        print("\nВыберите действие:")
        print("1. Проверить статус соединения")
        print("2. Непрерывный мониторинг")
        print("3. Тест скорости")
        print("4. Сетевая статистика")
        print("5. Выход")
        
        choice = input("\nВаш выбор: ").strip()
        
        if choice == "1":
            status = monitor.check_vpn_connection()
            print(f"\nСтатус: {'Подключено' if status.get('connected') else 'Отключено'}")
            if status.get('public_ip'):
                print(f"Публичный IP: {status['public_ip']}")
        
        elif choice == "2":
            interval = input("Интервал проверки (секунды, по умолчанию 10): ").strip()
            interval = int(interval) if interval.isdigit() else 10
            monitor.monitor_continuously(interval)
        
        elif choice == "3":
            result = monitor.test_connection_speed()
            if "error" not in result:
                print(f"\nРезультаты теста:")
                print(f"  Время загрузки: {result['download_time']:.2f}с")
                print(f"  Средняя задержка: {result['average_latency']:.2f}ms")
        
        elif choice == "4":
            stats = monitor.get_network_stats()
            print("\nСетевая статистика:")
            for key, value in stats.items():
                if 'bytes' in key:
                    print(f"  {key}: {value / 1024 / 1024:.2f} MB")
                else:
                    print(f"  {key}: {value}")
        
        elif choice == "5":
            print("Выход...")
            break
        
        else:
            print("Неверный выбор")


if __name__ == "__main__":
    main()


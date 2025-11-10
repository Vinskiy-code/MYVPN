"""
VPN Client для подключения к серверам в Германии
Опытная реализация с поддержкой WireGuard и OpenVPN
"""

import json
import os
import subprocess
import sys
import time
import logging
from typing import Optional, Dict, List
from pathlib import Path
import psutil
import requests
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives import serialization
import base64

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VPNClient:
    """Клиент для управления VPN соединениями"""
    
    def __init__(self, config_path: str = "config.json"):
        """Инициализация VPN клиента"""
        self.config_path = config_path
        self.config = self._load_config()
        self.current_connection: Optional[Dict] = None
        self.private_key: Optional[str] = None
        self.public_key: Optional[str] = None
        self._generate_keys()
        
    def _load_config(self) -> Dict:
        """Загрузка конфигурации"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"Конфигурационный файл {self.config_path} не найден")
            sys.exit(1)
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка парсинга конфигурации: {e}")
            sys.exit(1)
    
    def _generate_keys(self):
        """Генерация ключевой пары для WireGuard"""
        try:
            private_key_obj = X25519PrivateKey.generate()
            public_key_obj = private_key_obj.public_key()
            
            # Сериализация приватного ключа
            private_bytes = private_key_obj.private_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PrivateFormat.Raw,
                encryption_algorithm=serialization.NoEncryption()
            )
            self.private_key = base64.b64encode(private_bytes).decode('utf-8')
            
            # Сериализация публичного ключа
            public_bytes = public_key_obj.public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw
            )
            self.public_key = base64.b64encode(public_bytes).decode('utf-8')
            
            logger.info("Ключевая пара успешно сгенерирована")
        except Exception as e:
            logger.error(f"Ошибка генерации ключей: {e}")
    
    def get_servers(self, region: str = "germany") -> List[Dict]:
        """Получение списка серверов для региона"""
        servers = self.config.get("vpn", {}).get("servers", {}).get(region, [])
        if not servers:
            logger.warning(f"Серверы для региона {region} не найдены")
        return servers
    
    def get_best_server(self, region: str = "germany") -> Optional[Dict]:
        """Выбор лучшего сервера на основе ping"""
        servers = self.get_servers(region)
        if not servers:
            return None
        
        best_server = None
        best_latency = float('inf')
        
        logger.info(f"Проверка {len(servers)} серверов в регионе {region}...")
        
        for server in servers:
            try:
                # Простая проверка доступности
                ip = server.get("ip")
                if ip:
                    # В реальном приложении здесь бы был ping
                    latency = self._ping_server(ip)
                    if latency < best_latency:
                        best_latency = latency
                        best_server = server
                    logger.info(f"Сервер {server['name']}: {latency}ms")
            except Exception as e:
                logger.warning(f"Ошибка проверки сервера {server.get('name')}: {e}")
                continue
        
        if best_server:
            logger.info(f"Выбран сервер: {best_server['name']} (latency: {best_latency}ms)")
        return best_server
    
    def _ping_server(self, ip: str) -> float:
        """Проверка задержки до сервера"""
        try:
            if sys.platform == "win32":
                result = subprocess.run(
                    ["ping", "-n", "1", "-w", "1000", ip],
                    capture_output=True,
                    text=True,
                    timeout=2
                )
            else:
                result = subprocess.run(
                    ["ping", "-c", "1", "-W", "1", ip],
                    capture_output=True,
                    text=True,
                    timeout=2
                )
            
            # Простой парсинг (в реальном приложении нужен более надежный)
            if result.returncode == 0:
                return 50.0  # Заглушка
            return 999.0
        except:
            return 999.0
    
    def create_wireguard_config(self, server: Dict) -> str:
        """Создание конфигурации WireGuard"""
        config = f"""[Interface]
PrivateKey = {self.private_key}
Address = 10.0.0.2/32
DNS = {', '.join(server.get('dns', ['1.1.1.1']))}
MTU = {self.config.get('vpn', {}).get('mtu', 1420)}

[Peer]
PublicKey = {server.get('public_key', 'YOUR_PUBLIC_KEY_HERE')}
Endpoint = {server.get('endpoint', '')}
AllowedIPs = {server.get('allowed_ips', '0.0.0.0/0')}
PersistentKeepalive = {self.config.get('vpn', {}).get('keepalive', 25)}
"""
        return config
    
    def connect(self, region: str = "germany", server_name: Optional[str] = None) -> bool:
        """Подключение к VPN серверу"""
        try:
            if server_name:
                servers = self.get_servers(region)
                server = next((s for s in servers if s['name'] == server_name), None)
                if not server:
                    logger.error(f"Сервер {server_name} не найден")
                    return False
            else:
                server = self.get_best_server(region)
                if not server:
                    logger.error("Не удалось найти доступный сервер")
                    return False
            
            logger.info(f"Подключение к серверу {server['name']} ({server['ip']})...")
            
            # Создание конфигурации
            config_content = self.create_wireguard_config(server)
            config_path = Path("wg0.conf")
            
            with open(config_path, 'w', encoding='utf-8') as f:
                f.write(config_content)
            
            logger.info(f"Конфигурация сохранена в {config_path}")
            
            # Попытка подключения через WireGuard
            if self._is_wireguard_installed():
                try:
                    if sys.platform == "win32":
                        # Windows: использование wg-quick через WSL или нативный клиент
                        logger.info("Для Windows требуется установленный WireGuard клиент")
                        logger.info(f"Импортируйте конфигурацию из файла: {config_path.absolute()}")
                    else:
                        # Linux/Mac
                        result = subprocess.run(
                            ["sudo", "wg-quick", "up", "wg0"],
                            cwd=os.getcwd(),
                            capture_output=True,
                            text=True
                        )
                        if result.returncode == 0:
                            logger.info("VPN соединение установлено успешно!")
                            self.current_connection = server
                            return True
                        else:
                            logger.error(f"Ошибка подключения: {result.stderr}")
                except Exception as e:
                    logger.error(f"Ошибка выполнения команды WireGuard: {e}")
            else:
                logger.warning("WireGuard не установлен. Конфигурация создана, но подключение не выполнено.")
                logger.info(f"Установите WireGuard и используйте конфигурацию: {config_path.absolute()}")
            
            self.current_connection = server
            return True
            
        except Exception as e:
            logger.error(f"Ошибка подключения: {e}")
            return False
    
    def disconnect(self) -> bool:
        """Отключение от VPN"""
        try:
            if not self.current_connection:
                logger.warning("Нет активного соединения")
                return False
            
            if self._is_wireguard_installed():
                if sys.platform != "win32":
                    result = subprocess.run(
                        ["sudo", "wg-quick", "down", "wg0"],
                        capture_output=True,
                        text=True
                    )
                    if result.returncode == 0:
                        logger.info("VPN соединение разорвано")
                        self.current_connection = None
                        return True
            
            logger.info("Соединение отключено")
            self.current_connection = None
            return True
            
        except Exception as e:
            logger.error(f"Ошибка отключения: {e}")
            return False
    
    def _is_wireguard_installed(self) -> bool:
        """Проверка установки WireGuard"""
        try:
            if sys.platform == "win32":
                # Проверка наличия WireGuard в Windows
                return os.path.exists("C:\\Program Files\\WireGuard\\wireguard.exe")
            else:
                result = subprocess.run(
                    ["which", "wg-quick"],
                    capture_output=True
                )
                return result.returncode == 0
        except:
            return False
    
    def get_status(self) -> Dict:
        """Получение статуса VPN соединения"""
        status = {
            "connected": self.current_connection is not None,
            "server": self.current_connection,
            "public_key": self.public_key
        }
        
        if self.current_connection:
            try:
                # Проверка IP адреса
                response = requests.get("https://api.ipify.org?format=json", timeout=5)
                status["current_ip"] = response.json().get("ip", "Unknown")
            except:
                status["current_ip"] = "Unknown"
        
        return status
    
    def check_connection(self) -> bool:
        """Проверка состояния соединения"""
        if not self.current_connection:
            return False
        
        try:
            # Проверка доступности интернета через VPN
            response = requests.get("https://www.google.com", timeout=5)
            return response.status_code == 200
        except:
            return False


def main():
    """Главная функция"""
    print("=" * 60)
    print("VPN Client для Германии")
    print("=" * 60)
    print()
    
    client = VPNClient()
    
    while True:
        print("\nВыберите действие:")
        print("1. Подключиться к VPN (лучший сервер)")
        print("2. Подключиться к конкретному серверу")
        print("3. Отключиться от VPN")
        print("4. Статус соединения")
        print("5. Список серверов")
        print("6. Выход")
        
        choice = input("\nВаш выбор: ").strip()
        
        if choice == "1":
            client.connect(region="germany")
        elif choice == "2":
            servers = client.get_servers("germany")
            print("\nДоступные серверы:")
            for i, server in enumerate(servers, 1):
                print(f"{i}. {server['name']} - {server['ip']}")
            server_choice = input("\nВыберите сервер (номер): ").strip()
            try:
                server_index = int(server_choice) - 1
                if 0 <= server_index < len(servers):
                    client.connect(region="germany", server_name=servers[server_index]['name'])
                else:
                    print("Неверный выбор")
            except ValueError:
                print("Неверный ввод")
        elif choice == "3":
            client.disconnect()
        elif choice == "4":
            status = client.get_status()
            print(f"\nСтатус: {'Подключено' if status['connected'] else 'Отключено'}")
            if status['connected']:
                print(f"Сервер: {status['server']['name']}")
                print(f"IP: {status.get('current_ip', 'Unknown')}")
        elif choice == "5":
            servers = client.get_servers("germany")
            print("\nСерверы в Германии:")
            for server in servers:
                print(f"  - {server['name']}: {server['ip']}")
        elif choice == "6":
            if client.current_connection:
                client.disconnect()
            print("Выход...")
            break
        else:
            print("Неверный выбор")


if __name__ == "__main__":
    main()


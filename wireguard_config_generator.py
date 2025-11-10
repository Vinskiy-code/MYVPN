"""
Генератор конфигураций WireGuard для немецких серверов
"""

import json
import base64
from pathlib import Path
from typing import Dict, List
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives import serialization


class WireGuardConfigGenerator:
    """Генератор конфигураций WireGuard"""
    
    def __init__(self, config_path: str = "config.json"):
        """Инициализация генератора"""
        self.config_path = config_path
        self.config = self._load_config()
    
    def _load_config(self) -> Dict:
        """Загрузка конфигурации"""
        with open(self.config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def generate_private_key(self) -> str:
        """Генерация приватного ключа WireGuard"""
        private_key = X25519PrivateKey.generate()
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption()
        )
        return base64.b64encode(private_bytes).decode('utf-8')
    
    def create_client_config(self, server: Dict, private_key: str, 
                           client_ip: str = "10.0.0.2/32") -> str:
        """Создание конфигурации клиента"""
        dns_servers = server.get('dns', ['1.1.1.1', '1.0.0.1'])
        mtu = self.config.get('vpn', {}).get('mtu', 1420)
        keepalive = self.config.get('vpn', {}).get('keepalive', 25)
        
        config = f"""[Interface]
# Приватный ключ клиента
PrivateKey = {private_key}

# IP адрес клиента в VPN сети
Address = {client_ip}

# DNS серверы
DNS = {', '.join(dns_servers)}

# MTU размер
MTU = {mtu}

[Peer]
# Публичный ключ сервера
PublicKey = {server.get('public_key', 'YOUR_PUBLIC_KEY_HERE')}

# Адрес сервера
Endpoint = {server.get('endpoint', '')}

# Разрешенные IP адреса (0.0.0.0/0 = весь трафик)
AllowedIPs = {server.get('allowed_ips', '0.0.0.0/0')}

# Keepalive для поддержания соединения
PersistentKeepalive = {keepalive}
"""
        return config
    
    def generate_all_configs(self, output_dir: str = "wireguard_configs"):
        """Генерация конфигураций для всех серверов"""
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        servers = self.config.get("vpn", {}).get("servers", {}).get("germany", [])
        
        print(f"Генерация конфигураций для {len(servers)} серверов...")
        
        for i, server in enumerate(servers, 1):
            private_key = self.generate_private_key()
            client_ip = f"10.0.0.{i + 1}/32"
            
            config_content = self.create_client_config(server, private_key, client_ip)
            
            filename = f"{server['name'].lower().replace(' ', '_')}.conf"
            filepath = output_path / filename
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(config_content)
            
            print(f"✓ Создана конфигурация: {filepath}")
        
        print(f"\nВсе конфигурации сохранены в директории: {output_path.absolute()}")


def main():
    """Главная функция"""
    print("=" * 60)
    print("Генератор конфигураций WireGuard для Германии")
    print("=" * 60)
    print()
    
    generator = WireGuardConfigGenerator()
    generator.generate_all_configs()


if __name__ == "__main__":
    main()


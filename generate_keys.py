"""
Генератор ключей WireGuard для сервера и клиентов
"""

import base64
import json
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives import serialization


class WireGuardKeyGenerator:
    """Генератор ключей WireGuard"""
    
    @staticmethod
    def generate_keypair():
        """Генерация пары ключей (приватный и публичный)"""
        # Генерация приватного ключа
        private_key = X25519PrivateKey.generate()
        
        # Получение публичного ключа
        public_key = private_key.public_key()
        
        # Сериализация приватного ключа в формат WireGuard (32 байта, base64)
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption()
        )
        private_key_base64 = base64.b64encode(private_bytes).decode('utf-8')
        
        # Сериализация публичного ключа в формат WireGuard (32 байта, base64)
        public_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        public_key_base64 = base64.b64encode(public_bytes).decode('utf-8')
        
        return private_key_base64, public_key_base64
    
    @staticmethod
    def generate_server_keys():
        """Генерация ключей для сервера"""
        print("Генерация ключей для VPN сервера...")
        private_key, public_key = WireGuardKeyGenerator.generate_keypair()
        
        print("\n" + "="*60)
        print("КЛЮЧИ СЕРВЕРА WIREGUARD")
        print("="*60)
        print(f"\nПриватный ключ сервера (PrivateKey):")
        print(f"{private_key}")
        print(f"\nПубличный ключ сервера (PublicKey):")
        print(f"{public_key}")
        print("\n" + "="*60)
        print("\n⚠️  ВАЖНО: Сохраните приватный ключ в безопасном месте!")
        print("   Публичный ключ можно использовать в конфигурации клиентов.")
        print("="*60)
        
        return private_key, public_key
    
    @staticmethod
    def generate_client_keys():
        """Генерация ключей для клиента"""
        private_key, public_key = WireGuardKeyGenerator.generate_keypair()
        return private_key, public_key
    
    @staticmethod
    def update_config_with_server_keys(config_path: str = "config.json"):
        """Обновление конфигурации с реальными ключами сервера"""
        print("\nОбновление конфигурации с ключами сервера...")
        
        # Загрузка текущей конфигурации
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except FileNotFoundError:
            print(f"Ошибка: Файл {config_path} не найден")
            return
        
        # Генерация ключей для каждого сервера
        servers = config.get("vpn", {}).get("servers", {}).get("germany", [])
        
        if not servers:
            print("Ошибка: Серверы не найдены в конфигурации")
            return
        
        print(f"\nГенерация ключей для {len(servers)} серверов...")
        
        server_keys = {}
        
        for server in servers:
            server_name = server.get("name", "Unknown")
            print(f"\nГенерация ключей для {server_name}...")
            
            private_key, public_key = WireGuardKeyGenerator.generate_keypair()
            server_keys[server_name] = {
                "private_key": private_key,
                "public_key": public_key
            }
            
            # Обновление публичного ключа в конфигурации
            server["public_key"] = public_key
            
            print(f"✓ Ключи для {server_name} сгенерированы")
            print(f"  Публичный ключ: {public_key[:20]}...")
        
        # Сохранение обновленной конфигурации
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Конфигурация обновлена: {config_path}")
        
        # Сохранение приватных ключей серверов в отдельный файл
        keys_file = Path("server_keys.json")
        with open(keys_file, 'w', encoding='utf-8') as f:
            json.dump(server_keys, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Приватные ключи серверов сохранены в: {keys_file}")
        print("\n⚠️  ВАЖНО: Файл server_keys.json содержит приватные ключи!")
        print("   Храните его в безопасном месте и не коммитьте в Git!")
        
        return server_keys
    
    @staticmethod
    def create_server_config(server_name: str, server_ip: str, 
                            server_port: int = 51820, 
                            client_public_keys: list = None):
        """Создание конфигурации WireGuard для сервера"""
        server_private, server_public = WireGuardKeyGenerator.generate_keypair()
        
        config = f"""[Interface]
# Приватный ключ сервера
PrivateKey = {server_private}

# IP адрес сервера в VPN сети
Address = 10.0.0.1/24

# Порт для прослушивания
ListenPort = {server_port}

# Post-up и Post-down команды для настройки маршрутизации (Linux)
# PostUp = iptables -A FORWARD -i %i -j ACCEPT; iptables -A FORWARD -o %i -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
# PostDown = iptables -D FORWARD -i %i -j ACCEPT; iptables -D FORWARD -o %i -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

"""
        
        # Добавление клиентов
        if client_public_keys:
            for i, client_pub_key in enumerate(client_public_keys, 1):
                config += f"""[Peer]
# Клиент {i}
PublicKey = {client_pub_key}
AllowedIPs = 10.0.0.{i+1}/32

"""
        else:
            config += "# Добавьте клиентов в формате:\n"
            config += "# [Peer]\n"
            config += "# PublicKey = <публичный_ключ_клиента>\n"
            config += "# AllowedIPs = 10.0.0.2/32\n"
        
        return config, server_private, server_public


def main():
    """Главная функция"""
    print("="*60)
    print("Генератор ключей WireGuard для VPN серверов")
    print("="*60)
    print()
    
    while True:
        print("\nВыберите действие:")
        print("1. Сгенерировать ключи для сервера")
        print("2. Обновить config.json с ключами серверов")
        print("3. Создать конфигурацию сервера WireGuard")
        print("4. Сгенерировать ключи для клиента")
        print("5. Выход")
        
        choice = input("\nВаш выбор: ").strip()
        
        if choice == "1":
            WireGuardKeyGenerator.generate_server_keys()
        
        elif choice == "2":
            WireGuardKeyGenerator.update_config_with_server_keys()
        
        elif choice == "3":
            server_name = input("Имя сервера: ").strip() or "Frankfurt-1"
            server_ip = input("IP адрес сервера: ").strip() or "185.123.45.67"
            try:
                server_port = int(input("Порт (по умолчанию 51820): ").strip() or "51820")
            except ValueError:
                server_port = 51820
            
            config, private_key, public_key = WireGuardKeyGenerator.create_server_config(
                server_name, server_ip, server_port
            )
            
            filename = f"server_{server_name.lower().replace(' ', '_')}.conf"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(config)
            
            print(f"\n✓ Конфигурация сервера сохранена: {filename}")
            print(f"\nПубличный ключ сервера для клиентов: {public_key}")
        
        elif choice == "4":
            private_key, public_key = WireGuardKeyGenerator.generate_client_keys()
            print("\n" + "="*60)
            print("КЛЮЧИ КЛИЕНТА WIREGUARD")
            print("="*60)
            print(f"\nПриватный ключ клиента:")
            print(f"{private_key}")
            print(f"\nПубличный ключ клиента:")
            print(f"{public_key}")
            print("="*60)
            print("\nИспользуйте приватный ключ в конфигурации клиента [Interface]")
            print("Используйте публичный ключ для добавления клиента на сервер [Peer]")
        
        elif choice == "5":
            print("Выход...")
            break
        
        else:
            print("Неверный выбор")


if __name__ == "__main__":
    main()


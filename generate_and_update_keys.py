"""
Автоматическая генерация ключей сервера и обновление конфигурации
"""

import base64
import json
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives import serialization


def generate_keypair():
    """Генерация пары ключей WireGuard"""
    private_key = X25519PrivateKey.generate()
    public_key = private_key.public_key()
    
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption()
    )
    private_key_base64 = base64.b64encode(private_bytes).decode('utf-8')
    
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )
    public_key_base64 = base64.b64encode(public_bytes).decode('utf-8')
    
    return private_key_base64, public_key_base64


def update_config_with_keys():
    """Обновление config.json с реальными ключами серверов"""
    config_path = "config.json"
    
    # Загрузка конфигурации
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    servers = config.get("vpn", {}).get("servers", {}).get("germany", [])
    
    print("Генерация ключей для серверов...")
    print("="*60)
    
    server_keys = {}
    
    for server in servers:
        server_name = server.get("name", "Unknown")
        private_key, public_key = generate_keypair()
        
        server_keys[server_name] = {
            "private_key": private_key,
            "public_key": public_key
        }
        
        server["public_key"] = public_key
        
        print(f"\n{server_name}:")
        print(f"  Публичный ключ: {public_key}")
        print(f"  Приватный ключ: {private_key}")
    
    # Сохранение обновленной конфигурации
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    
    print("\n" + "="*60)
    print(f"[OK] Конфигурация обновлена: {config_path}")
    
    # Сохранение приватных ключей
    keys_file = Path("server_keys.json")
    with open(keys_file, 'w', encoding='utf-8') as f:
        json.dump(server_keys, f, indent=2, ensure_ascii=False)
    
    print(f"[OK] Приватные ключи сохранены: {keys_file}")
    print("\n[!] ВАЖНО: Храните server_keys.json в безопасном месте!")
    print("="*60)
    
    return server_keys


if __name__ == "__main__":
    update_config_with_keys()


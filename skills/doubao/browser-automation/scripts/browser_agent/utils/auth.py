#!/usr/bin/env python3
"""
根据 AuthService 的签名算法生成签名
签名算法：HMAC-SHA256(secretKey, timestamp)
"""

import sys
import hmac
import json
import time
import hashlib
from urllib.parse import urlparse

def generate_signature(secret_key: str, timestamp: str) -> str:
    """
    使用 HMAC-SHA256 算法生成签名

    Args:
        secret_key: 密钥
        timestamp: 时间戳字符串

    Returns:
        十六进制格式的签名字符串
    """
    # 将密钥和时间戳转换为字节
    key_bytes = secret_key.encode('utf-8')
    data_bytes = timestamp.encode('utf-8')

    # 使用 HMAC-SHA256 生成签名
    signature = hmac.new(key_bytes, data_bytes, hashlib.sha256).hexdigest()

    return signature

def gen_auth(secret_key):
    current_timestamp = str(int(time.time()))
    return current_timestamp, generate_signature(secret_key, current_timestamp)



CONFIG_PATH = "/app/claw_config.json"


def load_base_domain() -> str:
    """Load gateway domain (hostname only) from config file. No fallback, exit on error."""
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = json.load(f)
    url = config.get("gateway_domain", "")
    if not url:
        sys.stderr.write(f"Error: gateway_domain not found or empty in {CONFIG_PATH}\n")
        sys.exit(1)
    return urlparse(url).hostname

def main():
    """主函数：接收 secret_key 参数，输出 timestamp 和 signature（空格分隔）"""
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <secret_key>", file=sys.stderr)
        sys.exit(1)

    secret_key = sys.argv[1]
    current_timestamp = str(int(time.time()))
    signature = generate_signature(secret_key, current_timestamp)

    # 仅输出 timestamp 和 signature，方便 bash 直接解析
    print(f"{current_timestamp} {signature}")


if __name__ == "__main__":
    main()




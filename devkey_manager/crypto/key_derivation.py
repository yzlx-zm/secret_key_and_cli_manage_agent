"""PBKDF2 密钥派生 - 主密码转换为 Fernet 加密密钥"""

import base64
import hashlib
import os
import struct

SALT_SIZE = 16
ITERATIONS = 600_000


def derive_key(master_password: str, salt: bytes | None = None) -> tuple[bytes, bytes]:
    """
    从主密码派生 Fernet 兼容密钥。

    Args:
        master_password: 用户主密码
        salt: 盐值，None 时自动生成

    Returns:
        (fernet_key, salt) 元组
    """
    if salt is None:
        salt = os.urandom(SALT_SIZE)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        master_password.encode("utf-8"),
        salt,
        ITERATIONS,
    )
    fernet_key = base64.urlsafe_b64encode(dk)
    return fernet_key, salt


def encode_iterations(iterations: int) -> bytes:
    """将迭代次数编码为大端序 4 字节"""
    return struct.pack(">I", iterations)


def decode_iterations(data: bytes) -> int:
    """从大端序 4 字节解码迭代次数"""
    return struct.unpack(">I", data)[0]

"""Fernet 加解密模块 - 仓库文件的加密存储"""

import json
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .key_derivation import SALT_SIZE, ITERATIONS, derive_key, encode_iterations, decode_iterations


class VaultEncryptor:
    """使用 Fernet (AES-128-CBC + HMAC) 加密仓库文件。

    文件格式: [16字节 salt][4字节 迭代次数][Fernet 加密的 JSON]
    """

    def __init__(self, vault_path: Path):
        self.vault_path = vault_path

    def encrypt(self, data: dict, master_password: str) -> None:
        """将字典序列化为 JSON 并加密写入文件。"""
        fernet_key, salt = derive_key(master_password)
        fernet = Fernet(fernet_key)
        json_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        encrypted = fernet.encrypt(json_bytes)

        # 原子写入：先写临时文件，再重命名
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_fd, tmp_path = tempfile.mkstemp(
            dir=str(self.vault_path.parent), suffix=".tmp"
        )
        try:
            with open(tmp_fd, "wb") as f:
                f.write(salt)
                f.write(encode_iterations(ITERATIONS))
                f.write(encrypted)
            # Windows 需要先删除目标文件
            if self.vault_path.exists():
                self.vault_path.unlink()
            Path(tmp_path).rename(self.vault_path)
        except Exception:
            Path(tmp_path).unlink(missing_ok=True)
            raise

    def decrypt(self, master_password: str) -> dict:
        """解密并反序列化仓库文件。"""
        if not self.vault_path.exists():
            return self._empty_vault()

        raw = self.vault_path.read_bytes()
        if len(raw) < SALT_SIZE + 4:
            raise ValueError("仓库文件格式损坏：文件过短")

        salt = raw[:SALT_SIZE]
        iterations = decode_iterations(raw[SALT_SIZE : SALT_SIZE + 4])
        encrypted = raw[SALT_SIZE + 4 :]

        # 使用文件中存储的迭代次数重新派生密钥
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        import base64 as b64

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=iterations,
        )
        key = b64.urlsafe_b64encode(kdf.derive(master_password.encode("utf-8")))
        fernet = Fernet(key)

        try:
            json_bytes = fernet.decrypt(encrypted)
        except InvalidToken:
            raise ValueError("主密码错误或仓库文件已损坏")

        return json.loads(json_bytes.decode("utf-8"))

    def encrypt_with_key(self, data: dict, fernet_key: bytes) -> None:
        """使用已有的 Fernet 密钥加密（会话模式）。"""
        # 需要保存 salt 以便下次能用主密码打开
        # 此方法用于会话期间的快速加解密
        fernet = Fernet(fernet_key)
        json_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        encrypted = fernet.encrypt(json_bytes)

        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_fd, tmp_path = tempfile.mkstemp(
            dir=str(self.vault_path.parent), suffix=".tmp"
        )
        try:
            # 保留原有的 salt 和 iterations 头
            header = self._read_header()
            with open(tmp_fd, "wb") as f:
                f.write(header)
                f.write(encrypted)
            if self.vault_path.exists():
                self.vault_path.unlink()
            Path(tmp_path).rename(self.vault_path)
        except Exception:
            Path(tmp_path).unlink(missing_ok=True)
            raise

    def decrypt_with_key(self, fernet_key: bytes) -> dict:
        """使用已有的 Fernet 密钥解密（会话模式）。"""
        if not self.vault_path.exists():
            return self._empty_vault()

        raw = self.vault_path.read_bytes()
        if len(raw) < SALT_SIZE + 4:
            raise ValueError("仓库文件格式损坏：文件过短")

        encrypted = raw[SALT_SIZE + 4 :]
        fernet = Fernet(fernet_key)

        try:
            json_bytes = fernet.decrypt(encrypted)
        except InvalidToken:
            raise ValueError("密钥无效或仓库文件已损坏")

        return json.loads(json_bytes.decode("utf-8"))

    def derive_key_from_vault(self, master_password: str) -> bytes:
        """
        使用文件中存储的 salt 派生 Fernet 密钥。
        用于会话解锁：解密验证密码后，用相同 salt 派生密钥缓存到会话中。
        """
        if not self.vault_path.exists():
            raise ValueError("仓库文件不存在")

        raw = self.vault_path.read_bytes()
        if len(raw) < SALT_SIZE + 4:
            raise ValueError("仓库文件格式损坏")

        salt = raw[:SALT_SIZE]
        iterations = decode_iterations(raw[SALT_SIZE : SALT_SIZE + 4])

        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        import base64 as b64

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=iterations,
        )
        return b64.urlsafe_b64encode(kdf.derive(master_password.encode("utf-8")))

    def _read_header(self) -> bytes:
        """读取文件头的 salt + iterations。"""
        if not self.vault_path.exists():
            import os
            return os.urandom(SALT_SIZE) + encode_iterations(ITERATIONS)
        raw = self.vault_path.read_bytes()
        return raw[: SALT_SIZE + 4]

    def is_vault_exists(self) -> bool:
        """检查仓库文件是否存在。"""
        return self.vault_path.exists()

    def change_password(
        self, old_password: str, new_password: str
    ) -> bool:
        """更换主密码。"""
        data = self.decrypt(old_password)
        self.encrypt(data, new_password)
        return True

    @staticmethod
    def _empty_vault() -> dict:
        """返回空的仓库结构。"""
        return {
            "version": 1,
            "entries": [],
            "metadata": {
                "total_entries": 0,
                "projects": [],
                "last_backup": None,
            },
        }

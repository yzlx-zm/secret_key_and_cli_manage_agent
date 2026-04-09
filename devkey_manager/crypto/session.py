"""会话管理模块 - 解锁后密钥缓存在内存，超时自动锁定"""

from datetime import datetime, timedelta
from typing import Optional

from ..utils.logger import setup_logger

logger = setup_logger("devkey.session")


class SessionManager:
    """管理解锁会话状态，支持自动锁定超时。"""

    def __init__(self, timeout_minutes: int = 15):
        self._fernet_key: Optional[bytes] = None
        self._unlocked_at: Optional[datetime] = None
        self._timeout = timedelta(minutes=timeout_minutes)
        self._timeout_minutes = timeout_minutes

    @property
    def fernet_key(self) -> Optional[bytes]:
        """获取缓存的 Fernet 密钥，超时返回 None。"""
        if self._fernet_key is None:
            return None
        if datetime.now() - self._unlocked_at > self._timeout:
            self.lock()
            logger.info("会话已超时自动锁定")
            return None
        return self._fernet_key

    @property
    def timeout_minutes(self) -> int:
        return self._timeout_minutes

    def unlock(self, fernet_key: bytes) -> None:
        """使用已派生的 Fernet 密钥解锁会话。"""
        self._fernet_key = fernet_key
        self._unlocked_at = datetime.now()
        logger.info("会话已解锁")

    def lock(self) -> None:
        """锁定会话，清除内存中的密钥。"""
        self._fernet_key = None
        self._unlocked_at = None
        logger.info("会话已锁定")

    def is_unlocked(self) -> bool:
        """检查会话是否活跃且未超时。"""
        return self.fernet_key is not None

    def refresh_timeout(self) -> None:
        """刷新超时计时器（每次操作后调用）。"""
        if self._fernet_key is not None:
            self._unlocked_at = datetime.now()

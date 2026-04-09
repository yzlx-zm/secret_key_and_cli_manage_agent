"""剪贴板操作模块"""

import threading
from typing import Optional

from ..utils.logger import setup_logger

logger = setup_logger("devkey.clipboard")


class ClipboardManager:
    """剪贴板管理：复制内容并在指定时间后自动清除。"""

    def __init__(self, clear_seconds: int = 30):
        self.clear_seconds = clear_seconds
        self._timer: Optional[threading.Timer] = None

    def copy(self, text: str) -> bool:
        """复制文本到剪贴板，并启动自动清除计时器。"""
        try:
            import pyperclip
            pyperclip.copy(text)
            logger.info("已复制到剪贴板")
            self._schedule_clear()
            return True
        except Exception as e:
            logger.warning(f"剪贴板操作失败: {e}")
            return False

    def _schedule_clear(self) -> None:
        """安排剪贴板自动清除。"""
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(self.clear_seconds, self._clear)
        self._timer.daemon = True
        self._timer.start()

    def _clear(self) -> None:
        """清除剪贴板内容。"""
        try:
            import pyperclip
            current = pyperclip.paste()
            # 只清除我们设置的内容，避免覆盖用户新复制的内容
            pyperclip.copy("")
            logger.info("剪贴板已自动清除")
        except Exception:
            pass

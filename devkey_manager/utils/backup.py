"""备份与恢复模块"""

import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..utils.logger import setup_logger

logger = setup_logger("devkey.backup")


class BackupManager:
    """仓库文件备份与恢复。"""

    def __init__(self, vault_path: Path, backup_dir: Path):
        self.vault_path = vault_path
        self.backup_dir = backup_dir
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def create_backup(self) -> Optional[Path]:
        """创建带时间戳的备份。"""
        if not self.vault_path.exists():
            logger.warning("仓库文件不存在，无法备份")
            return None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.backup_dir / f"vault_backup_{timestamp}.dat"
        try:
            shutil.copy2(self.vault_path, backup_path)
            logger.info(f"备份已创建: {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"备份失败: {e}")
            return None

    def restore_backup(self, backup_path: Path) -> bool:
        """从备份文件恢复。"""
        if not backup_path.exists():
            logger.error(f"备份文件不存在: {backup_path}")
            return False

        try:
            # 先备份当前文件
            if self.vault_path.exists():
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                pre_restore = self.backup_dir / f"vault_pre_restore_{timestamp}.dat"
                shutil.copy2(self.vault_path, pre_restore)

            shutil.copy2(backup_path, self.vault_path)
            logger.info(f"已从备份恢复: {backup_path}")
            return True
        except Exception as e:
            logger.error(f"恢复失败: {e}")
            return False

    def list_backups(self) -> list[Path]:
        """列出所有备份文件，按时间降序。"""
        backups = sorted(
            self.backup_dir.glob("vault_backup_*.dat"),
            reverse=True,
        )
        return backups

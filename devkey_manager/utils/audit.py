"""审计日志模块 - JSONL 格式记录所有操作"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .logger import setup_logger

logger = setup_logger("devkey.audit")


class AuditLogger:
    """以 JSONL 格式记录所有仓库操作。"""

    def __init__(self, log_path: Path):
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(
        self,
        action: str,
        entry_id: Optional[str] = None,
        details: Optional[dict] = None,
    ) -> None:
        """记录一条审计日志。"""
        record = {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "entry_id": entry_id,
            "details": details or {},
        }
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning(f"审计日志写入失败: {e}")

    def query_recent(self, limit: int = 50) -> list[dict]:
        """查询最近的审计记录。"""
        if not self.log_path.exists():
            return []

        records = []
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            return []

        for line in reversed(lines[-limit:]):
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        return records[:limit]

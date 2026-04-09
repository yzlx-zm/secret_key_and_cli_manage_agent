"""数据导入导出模块"""

import json
from pathlib import Path
from typing import Optional

import yaml

from ..store.models import VaultEntry, VaultFile, EntryType
from ..utils.logger import setup_logger

logger = setup_logger("devkey.import_export")


def export_vault(vault: VaultFile, path: Path, format: str = "json") -> bool:
    """
    导出仓库数据到文件。

    Args:
        vault: 仓库数据
        path: 导出文件路径
        format: "json" 或 "yaml"
    """
    try:
        data = vault.model_dump(mode="json")
        path.parent.mkdir(parents=True, exist_ok=True)

        if format.lower() == "yaml":
            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        else:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"数据已导出到: {path}")
        return True
    except Exception as e:
        logger.error(f"导出失败: {e}")
        return False


def import_vault(path: Path) -> Optional[VaultFile]:
    """
    从文件导入仓库数据。

    Args:
        path: 导入文件路径

    Returns:
        VaultFile 或 None（导入失败时）
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        if path.suffix.lower() in (".yaml", ".yml"):
            data = yaml.safe_load(content)
        else:
            data = json.loads(content)

        vault = VaultFile(**data)
        logger.info(f"从 {path} 导入了 {len(vault.entries)} 条记录")
        return vault
    except Exception as e:
        logger.error(f"导入失败: {e}")
        return None

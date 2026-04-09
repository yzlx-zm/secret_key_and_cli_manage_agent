"""全局配置管理"""

import json
from pathlib import Path
from typing import Optional

from ..store.models import AppConfig
from ..utils.logger import setup_logger

logger = setup_logger("devkey.config")

DEFAULT_CONFIG_FILENAME = "config.json"


class Settings:
    """应用配置管理器。"""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.config_path = data_dir / DEFAULT_CONFIG_FILENAME
        self._config: Optional[AppConfig] = None

    @property
    def config(self) -> AppConfig:
        """获取当前配置，未加载时从文件读取。"""
        if self._config is None:
            self._config = self.load()
        return self._config

    def load(self) -> AppConfig:
        """从文件加载配置。"""
        if not self.config_path.exists():
            return AppConfig()
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return AppConfig(**data)
        except Exception as e:
            logger.warning(f"配置加载失败，使用默认值: {e}")
            return AppConfig()

    def save(self, config: Optional[AppConfig] = None) -> None:
        """保存配置到文件。"""
        if config:
            self._config = config
        if self._config is None:
            return

        self.data_dir.mkdir(parents=True, exist_ok=True)
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(
                    self._config.model_dump(mode="json"),
                    f, ensure_ascii=False, indent=2,
                )
        except Exception as e:
            logger.error(f"配置保存失败: {e}")

    def update_llm_provider(
        self,
        provider_name: str,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        """更新指定 LLM 提供者的配置。"""
        cfg = self.config
        providers = cfg.llm.setdefault("providers", {})
        provider = providers.setdefault(provider_name, {})
        if api_key is not None:
            provider["api_key"] = api_key
        if model is not None:
            provider["model"] = model
        if base_url is not None:
            provider["base_url"] = base_url
        self.save()

    def set_active_provider(self, provider_name: str) -> None:
        """设置活跃的 LLM 提供者。"""
        self.config.llm["active_provider"] = provider_name
        self.save()

    def get_active_provider(self) -> str:
        """获取当前活跃提供者名称。"""
        return self.config.llm.get("active_provider", "ollama")

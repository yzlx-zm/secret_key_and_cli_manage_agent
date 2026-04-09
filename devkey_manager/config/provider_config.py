"""LLM 提供者配置管理"""

from typing import Optional


class ProviderConfig:
    """LLM 提供者配置辅助类。"""

    @staticmethod
    def get_default_providers() -> dict:
        """返回默认的提供者配置。"""
        return {
            "active_provider": "ollama",
            "providers": {
                "openai": {
                    "api_key": None,
                    "model": "gpt-4o-mini",
                    "base_url": None,
                    "temperature": 0.3,
                    "max_tokens": 1024,
                },
                "claude": {
                    "api_key": None,
                    "model": "claude-sonnet-4-6",
                    "base_url": None,
                    "temperature": 0.3,
                    "max_tokens": 1024,
                },
                "ollama": {
                    "api_key": None,
                    "model": "qwen2.5:7b",
                    "base_url": "http://localhost:11434",
                    "temperature": 0.3,
                    "max_tokens": 1024,
                },
            },
        }

    @staticmethod
    def validate_provider(name: str, config: dict) -> list[str]:
        """验证提供者配置，返回错误列表。"""
        errors = []
        if name == "ollama":
            # Ollama 不需要 API Key
            if not config.get("base_url"):
                errors.append("Ollama 需要配置 base_url")
        elif name in ("openai", "claude"):
            if not config.get("api_key"):
                errors.append(f"{name} 需要配置 API Key")
        else:
            errors.append(f"未知的提供者: {name}")
        return errors

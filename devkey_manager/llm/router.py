"""LLM 路由器 - 多模型管理与切换"""

from typing import Optional

from .base import BaseLLMClient
from .openai_client import OpenAIClient
from .claude_client import ClaudeClient
from .ollama_client import OllamaClient
from .errors import LLMError
from ..utils.logger import setup_logger

logger = setup_logger("devkey.llm.router")


class LLMRouter:
    """LLM 提供者管理：切换、回退、健康检查、动态添加。"""

    def __init__(self, config: dict):
        self._providers: dict[str, BaseLLMClient] = {}
        self._active_name: str = config.get("active_provider", "ollama")
        self._init_providers(config)

    def _init_providers(self, config: dict) -> None:
        """根据配置初始化所有提供者。"""
        providers_config = config.get("providers", {})

        # Ollama - 始终初始化（不需要 API Key）
        ollama_cfg = providers_config.get("ollama", {})
        self._providers["ollama"] = OllamaClient(
            model=ollama_cfg.get("model", "qwen2.5:7b"),
            base_url=ollama_cfg.get("base_url", "http://localhost:11434"),
            default_temperature=ollama_cfg.get("temperature", 0.3),
            default_max_tokens=ollama_cfg.get("max_tokens", 1024),
        )

        # OpenAI
        openai_cfg = providers_config.get("openai", {})
        if openai_cfg.get("api_key"):
            self._providers["openai"] = OpenAIClient(
                api_key=openai_cfg["api_key"],
                model=openai_cfg.get("model", "gpt-4o-mini"),
                base_url=openai_cfg.get("base_url"),
                default_temperature=openai_cfg.get("temperature", 0.3),
                default_max_tokens=openai_cfg.get("max_tokens", 1024),
            )

        # Claude
        claude_cfg = providers_config.get("claude", {})
        if claude_cfg.get("api_key"):
            self._providers["claude"] = ClaudeClient(
                api_key=claude_cfg["api_key"],
                model=claude_cfg.get("model", "claude-sonnet-4-6"),
                default_temperature=claude_cfg.get("temperature", 0.3),
                default_max_tokens=claude_cfg.get("max_tokens", 1024),
            )

        # 自定义提供者（任何 OpenAI 兼容接口，如 DeepSeek）
        for name, cfg in providers_config.items():
            if name in ("ollama", "openai", "claude"):
                continue
            if cfg.get("api_key") or cfg.get("base_url"):
                self._providers[name] = OpenAIClient(
                    api_key=cfg.get("api_key"),
                    model=cfg.get("model", name),
                    base_url=cfg.get("base_url"),
                    default_temperature=cfg.get("temperature", 0.3),
                    default_max_tokens=cfg.get("max_tokens", 1024),
                )

        # 验证 active_provider 是否存在
        if self._active_name not in self._providers:
            available = list(self._providers.keys())
            if available:
                self._active_name = available[0]
                logger.warning(
                    f"配置的 provider '{self._active_name}' 不可用，切换到 '{self._active_name}'"
                )
            else:
                raise LLMError("没有可用的 LLM 提供者，请配置至少一个")

    def add_provider(self, name: str, api_key: str, model: str,
                     base_url: str, temperature: float = 0.3,
                     max_tokens: int = 1024) -> None:
        """动态添加一个自定义 LLM 提供者（OpenAI 兼容接口）。"""
        self._providers[name] = OpenAIClient(
            api_key=api_key,
            model=model,
            base_url=base_url,
            default_temperature=temperature,
            default_max_tokens=max_tokens,
        )
        logger.info(f"已添加提供者: {name} (model={model}, base_url={base_url})")

    def remove_provider(self, name: str) -> bool:
        """移除一个提供者（不允许移除当前活跃的）。"""
        if name not in self._providers:
            return False
        if name == self._active_name:
            return False
        del self._providers[name]
        logger.info(f"已移除提供者: {name}")
        return True

    @property
    def active_client(self) -> BaseLLMClient:
        """获取当前活跃的客户端。"""
        return self._providers[self._active_name]

    @property
    def active_name(self) -> str:
        return self._active_name

    def switch_provider(self, name: str) -> bool:
        """切换活跃的提供者。"""
        if name not in self._providers:
            logger.error(f"未知的提供者: {name}")
            return False
        self._active_name = name
        logger.info(f"已切换 LLM 提供者: {name}")
        return True

    def list_providers(self) -> list[dict]:
        """列出所有提供者及其状态。"""
        result = []
        for name, client in self._providers.items():
            result.append({
                "name": name,
                "model": client._default_model,
                "active": name == self._active_name,
                "available": client.is_available(),
            })
        return result

    def health_check(self) -> dict[str, bool]:
        """检查所有提供者的可用性。"""
        results = {}
        for name, client in self._providers.items():
            try:
                results[name] = client.is_available()
            except Exception:
                results[name] = False
        return results

    def generate_with_fallback(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """使用活跃提供者生成，失败时自动回退到其他提供者。"""
        errors = []

        # 先尝试活跃提供者
        try:
            return self.active_client.generate_with_system(
                system_prompt, user_prompt, max_tokens, temperature
            )
        except LLMError as e:
            errors.append(f"{self._active_name}: {e}")
            logger.warning(f"活跃提供者 {self._active_name} 失败: {e}")

        # 回退到其他可用提供者
        for name, client in self._providers.items():
            if name == self._active_name:
                continue
            try:
                result = client.generate_with_system(
                    system_prompt, user_prompt, max_tokens, temperature
                )
                logger.info(f"回退到 {name} 成功")
                return result
            except LLMError as e:
                errors.append(f"{name}: {e}")
                logger.warning(f"回退到 {name} 也失败: {e}")

        raise LLMError(
            f"所有 LLM 提供者均不可用:\n" + "\n".join(errors)
        )

"""Anthropic Claude 客户端"""

from typing import Optional

from .base import BaseLLMClient
from .errors import APIKeyError, ConnectionError, LLMError
from ..utils.logger import setup_logger

logger = setup_logger("devkey.llm.claude")


class ClaudeClient(BaseLLMClient):
    """Anthropic Claude API 客户端。"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-sonnet-4-6",
        default_temperature: float = 0.3,
        default_max_tokens: int = 1024,
    ):
        self._api_key = api_key
        self._model = model
        self._temperature = default_temperature
        self._max_tokens = default_max_tokens

    @property
    def name(self) -> str:
        return "claude"

    @property
    def _default_model(self) -> str:
        return "claude-sonnet-4-6"

    def _get_client(self):
        """延迟初始化 Anthropic 客户端。"""
        try:
            import anthropic
            return anthropic.Anthropic(api_key=self._api_key)
        except ImportError:
            raise LLMError("anthropic 库未安装，请运行: pip install anthropic")

    def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        client = self._get_client()
        try:
            response = client.messages.create(
                model=self._model,
                max_tokens=max_tokens or self._max_tokens,
                temperature=temperature or self._temperature,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text.strip()
        except Exception as e:
            error_msg = str(e).lower()
            if "api_key" in error_msg or "unauthorized" in error_msg or "401" in error_msg:
                raise APIKeyError(f"Claude API Key 无效: {e}")
            if "rate" in error_msg or "429" in error_msg:
                raise ConnectionError(f"请求频率超限: {e}")
            if "connection" in error_msg or "timeout" in error_msg:
                raise ConnectionError(f"连接失败: {e}")
            raise LLMError(f"Claude 调用失败: {e}")

    def generate_with_system(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        client = self._get_client()
        try:
            response = client.messages.create(
                model=self._model,
                max_tokens=max_tokens or self._max_tokens,
                temperature=temperature or self._temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return response.content[0].text.strip()
        except Exception as e:
            raise LLMError(f"Claude 调用失败: {e}")

    def is_available(self) -> bool:
        if not self._api_key:
            return False
        try:
            # 尝试简单调用验证
            client = self._get_client()
            return True
        except Exception:
            return False

"""OpenAI 客户端 - 支持 OpenAI 及兼容 API（如 DeepSeek）"""

from typing import Optional

from .base import BaseLLMClient
from .errors import APIKeyError, ConnectionError, LLMError
from ..utils.logger import setup_logger

logger = setup_logger("devkey.llm.openai")


class OpenAIClient(BaseLLMClient):
    """OpenAI API 客户端，支持自定义 base_url。"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        base_url: Optional[str] = None,
        default_temperature: float = 0.3,
        default_max_tokens: int = 1024,
    ):
        self._api_key = api_key
        self._model = model
        self._base_url = base_url
        self._temperature = default_temperature
        self._max_tokens = default_max_tokens

    @property
    def name(self) -> str:
        return "openai"

    @property
    def _default_model(self) -> str:
        return "gpt-4o-mini"

    def _get_client(self):
        """延迟初始化 OpenAI 客户端。"""
        try:
            from openai import OpenAI
            kwargs = {"api_key": self._api_key}
            if self._base_url:
                kwargs["base_url"] = self._base_url
            return OpenAI(**kwargs)
        except ImportError:
            raise LLMError("openai 库未安装，请运行: pip install openai")

    def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        client = self._get_client()
        try:
            response = client.chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens or self._max_tokens,
                temperature=temperature or self._temperature,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            error_msg = str(e).lower()
            if "api_key" in error_msg or "unauthorized" in error_msg:
                raise APIKeyError(f"OpenAI API Key 无效: {e}")
            if "rate_limit" in error_msg or "429" in error_msg:
                raise ConnectionError(f"请求频率超限: {e}")
            if "connection" in error_msg or "timeout" in error_msg:
                raise ConnectionError(f"连接失败: {e}")
            raise LLMError(f"OpenAI 调用失败: {e}")

    def generate_with_system(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        client = self._get_client()
        try:
            response = client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tokens or self._max_tokens,
                temperature=temperature or self._temperature,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            raise LLMError(f"OpenAI 调用失败: {e}")

    def is_available(self) -> bool:
        if not self._api_key:
            return False
        try:
            client = self._get_client()
            client.models.list()
            return True
        except Exception:
            return False

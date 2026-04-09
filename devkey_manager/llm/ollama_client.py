"""Ollama 客户端 - 通过 OpenAI 兼容接口访问本地模型"""

from typing import Optional

from .base import BaseLLMClient
from .errors import ConnectionError, LLMError
from ..utils.logger import setup_logger

logger = setup_logger("devkey.llm.ollama")


class OllamaClient(BaseLLMClient):
    """Ollama 本地模型客户端，使用 OpenAI 兼容 API。"""

    def __init__(
        self,
        model: str = "qwen2.5:7b",
        base_url: str = "http://localhost:11434",
        default_temperature: float = 0.3,
        default_max_tokens: int = 1024,
    ):
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._temperature = default_temperature
        self._max_tokens = default_max_tokens

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def _default_model(self) -> str:
        return "qwen2.5:7b"

    def _get_client(self):
        """延迟初始化客户端（OpenAI SDK 兼容模式）。"""
        try:
            from openai import OpenAI
            return OpenAI(
                base_url=f"{self._base_url}/v1",
                api_key="ollama",  # Ollama 不需要 API Key
            )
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
            if "connection" in error_msg or "refused" in error_msg:
                raise ConnectionError(
                    f"无法连接 Ollama ({self._base_url})，请确认 Ollama 已启动"
                )
            raise LLMError(f"Ollama 调用失败: {e}")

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
            raise LLMError(f"Ollama 调用失败: {e}")

    def is_available(self) -> bool:
        """检查 Ollama 服务是否可达。"""
        try:
            import urllib.request
            url = f"{self._base_url}/api/tags"
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

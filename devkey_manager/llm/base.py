"""LLM 客户端抽象基类"""

from abc import ABC, abstractmethod
from typing import Optional


class BaseLLMClient(ABC):
    """所有 LLM 客户端的抽象基类。"""

    @property
    @abstractmethod
    def name(self) -> str:
        """客户端名称标识"""
        ...

    @property
    @abstractmethod
    def _default_model(self) -> str:
        """默认模型名称"""
        ...

    @abstractmethod
    def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """
        发送 prompt 并返回生成的文本。

        Args:
            prompt: 用户输入
            max_tokens: 最大生成 token 数
            temperature: 生成温度

        Returns:
            生成的文本
        """
        ...

    @abstractmethod
    def generate_with_system(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """
        使用系统 prompt + 用户 prompt 生成文本。

        Args:
            system_prompt: 系统提示词
            user_prompt: 用户输入
            max_tokens: 最大生成 token 数
            temperature: 生成温度

        Returns:
            生成的文本
        """
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """检查客户端是否可用（API Key 是否配置、服务是否可达）。"""
        ...

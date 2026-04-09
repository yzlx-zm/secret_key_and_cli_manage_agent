"""LLM 自定义异常"""


class LLMError(Exception):
    """LLM 基础异常"""
    pass


class APIKeyError(LLMError):
    """API 密钥缺失或无效"""
    pass


class RateLimitError(LLMError):
    """请求频率超限"""
    pass


class ConnectionError(LLMError):
    """连接失败"""
    pass


class ModelNotAvailableError(LLMError):
    """模型不可用"""
    pass

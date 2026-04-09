"""数据模型定义 - 使用 Pydantic 进行数据验证"""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class EntryType(str, Enum):
    """条目类型枚举"""
    ENV_VAR = "env_var"
    CREDENTIAL = "credential"
    API_KEY = "api_key"
    SSH_KEY = "ssh_key"
    CONNECTION = "connection"
    NOTE = "note"


class ActionType(str, Enum):
    """意图动作类型"""
    STORE = "store"
    QUERY = "query"
    UPDATE = "update"
    DELETE = "delete"
    LIST = "list"
    GENERATE_PASSWORD = "generate_password"
    IMPORT_DATA = "import_data"
    EXPORT_DATA = "export_data"
    BACKUP = "backup"
    HELP = "help"
    CHITCHAT = "chitchat"


class VaultEntry(BaseModel):
    """仓库条目模型"""
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    entry_type: EntryType
    title: str
    project: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    data: dict[str, str | list[str]] = Field(default_factory=dict)
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    version: int = 1
    is_deleted: bool = False

    def build_search_text(self) -> str:
        """构建用于搜索的文本"""
        parts = [
            self.title,
            self.project or "",
            self.description or "",
            " ".join(self.tags),
        ]
        for v in self.data.values():
            if isinstance(v, str):
                parts.append(v)
            elif isinstance(v, list):
                parts.extend(str(item) for item in v)
        return " ".join(p.lower() for p in parts if p)


class VaultFile(BaseModel):
    """加密仓库文件结构"""
    version: int = 1
    entries: list[VaultEntry] = Field(default_factory=list)
    metadata: dict = Field(default_factory=lambda: {
        "total_entries": 0,
        "projects": [],
        "last_backup": None,
    })


class ParsedIntent(BaseModel):
    """LLM 解析后的用户意图"""
    action: ActionType
    entry_type: Optional[str] = None
    project: Optional[str] = None
    title: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    data: Optional[dict] = None
    search_query: Optional[str] = None
    entry_id: Optional[str] = None
    confidence: float = 0.0
    reply: str = ""


class ExecutionResult(BaseModel):
    """操作执行结果"""
    success: bool
    message: str
    data: Optional[dict | list] = None
    copy_to_clipboard: Optional[str] = None


class LLMProviderConfig(BaseModel):
    """单个 LLM 提供者配置"""
    api_key: Optional[str] = None
    model: str = ""
    base_url: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 1024


class AppConfig(BaseModel):
    """应用全局配置"""
    llm: dict = Field(default_factory=lambda: {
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
    })
    session: dict = Field(default_factory=lambda: {
        "auto_lock_minutes": 15,
        "clipboard_clear_seconds": 30,
    })
    ui: dict = Field(default_factory=lambda: {
        "language": "zh-CN",
        "color_theme": "dark",
    })

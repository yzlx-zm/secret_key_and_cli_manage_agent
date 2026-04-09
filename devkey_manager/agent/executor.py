"""意图执行器 - 将解析后的意图分发到对应的操作"""

from datetime import datetime
from typing import Optional

from ..store.models import (
    ActionType,
    EntryType,
    ExecutionResult,
    ParsedIntent,
    VaultEntry,
)
from ..store.repository import VaultRepository
from ..store.search import SearchEngine
from ..utils.audit import AuditLogger
from ..utils.clipboard import ClipboardManager
from ..utils.password_gen import PasswordGenerator
from ..utils.import_export import export_vault, import_vault
from ..utils.backup import BackupManager
from ..utils.logger import setup_logger

logger = setup_logger("devkey.executor")


class Executor:
    """意图执行器：将 ParsedIntent 分发到对应的操作。"""

    def __init__(
        self,
        repo: VaultRepository,
        search_engine: SearchEngine,
        clipboard: ClipboardManager,
        password_gen: PasswordGenerator,
        audit: AuditLogger,
        backup_manager: BackupManager,
    ):
        self.repo = repo
        self.search_engine = search_engine
        self.clipboard = clipboard
        self.password_gen = password_gen
        self.audit = audit
        self.backup_manager = backup_manager

    def execute(self, intent: ParsedIntent) -> ExecutionResult:
        """根据意图执行对应操作。"""
        handlers = {
            ActionType.STORE: self._handle_store,
            ActionType.QUERY: self._handle_query,
            ActionType.UPDATE: self._handle_update,
            ActionType.DELETE: self._handle_delete,
            ActionType.LIST: self._handle_list,
            ActionType.GENERATE_PASSWORD: self._handle_gen_password,
            ActionType.EXPORT_DATA: self._handle_export,
            ActionType.IMPORT_DATA: self._handle_import,
            ActionType.BACKUP: self._handle_backup,
            ActionType.HELP: self._handle_help,
            ActionType.CHITCHAT: self._handle_chitchat,
        }
        handler = handlers.get(intent.action, self._handle_unknown)
        try:
            return handler(intent)
        except PermissionError as e:
            return ExecutionResult(success=False, message=str(e))
        except Exception as e:
            logger.error(f"执行失败: {e}")
            return ExecutionResult(
                success=False, message=f"操作失败: {e}"
            )

    def _handle_store(self, intent: ParsedIntent) -> ExecutionResult:
        """处理存储操作。"""
        entry_type_str = intent.entry_type or "note"
        try:
            entry_type = EntryType(entry_type_str)
        except ValueError:
            entry_type = EntryType.NOTE

        entry = VaultEntry(
            entry_type=entry_type,
            title=intent.title or self._auto_title(intent),
            project=intent.project,
            tags=intent.tags,
            data=intent.data or {},
            description=intent.reply,
        )

        entry_id = self.repo.add(entry)
        self.audit.log("store", entry_id, {
            "title": entry.title,
            "project": entry.project,
            "type": entry_type_str,
        })

        return ExecutionResult(
            success=True,
            message=f"已存储: {entry.title}",
            data={"id": entry_id, "title": entry.title, "project": entry.project, "type": entry_type_str},
        )

    def _handle_query(self, intent: ParsedIntent) -> ExecutionResult:
        """处理查询操作。"""
        entries = self.repo.search(
            query=intent.search_query,
            project=intent.project,
            entry_type=EntryType(intent.entry_type) if intent.entry_type else None,
        )

        if not entries:
            return ExecutionResult(
                success=True,
                message="未找到匹配的条目",
                data=[],
            )

        # 排序搜索结果
        results_with_score = self.search_engine.search(
            entries, intent.search_query or ""
        )
        if results_with_score:
            sorted_entries = [e for e, _ in results_with_score]
        else:
            sorted_entries = entries

        # 自动复制第一个结果的敏感数据到剪贴板
        clipboard_text = self._extract_clipboard_text(sorted_entries[0])
        if clipboard_text:
            self.clipboard.copy(clipboard_text)

        self.audit.log("query", details={
            "query": intent.search_query,
            "results": len(sorted_entries),
        })

        return ExecutionResult(
            success=True,
            message=f"找到 {len(sorted_entries)} 条结果",
            data=[e.model_dump(mode="json") for e in sorted_entries],
            copy_to_clipboard=clipboard_text,
        )

    def _handle_update(self, intent: ParsedIntent) -> ExecutionResult:
        """处理更新操作。"""
        # 先搜索找到目标条目
        entries = self.repo.search(
            query=intent.search_query,
            project=intent.project,
        )
        if not entries:
            return ExecutionResult(
                success=False,
                message="未找到要更新的条目",
            )

        updates = {}
        if intent.data:
            updates["data"] = intent.data
        if intent.title:
            updates["title"] = intent.title
        if intent.tags:
            updates["tags"] = intent.tags
        if intent.project:
            updates["project"] = intent.project

        entry = entries[0]
        updated = self.repo.update(entry.id, updates)
        if updated:
            self.audit.log("update", entry.id, updates)
            return ExecutionResult(
                success=True,
                message=f"已更新: {updated.title}",
                data=updated.model_dump(mode="json"),
            )
        return ExecutionResult(success=False, message="更新失败")

    def _handle_delete(self, intent: ParsedIntent) -> ExecutionResult:
        """处理删除操作（需要用户确认）。"""
        entries = self.repo.search(
            query=intent.search_query,
            project=intent.project,
        )
        if not entries:
            return ExecutionResult(
                success=False,
                message="未找到要删除的条目",
            )

        # 展示匹配结果并要求确认
        entry = entries[0]
        return ExecutionResult(
            success=True,
            message=f"确认删除？找到以下条目：\n"
                    f"  ID: {entry.id}\n"
                    f"  标题: {entry.title}\n"
                    f"  项目: {entry.project or '-'}\n"
                    f"  类型: {entry.entry_type.value}\n\n"
                    f"输入 /confirm_delete {entry.id} 确认删除，或忽略取消。",
            data={"confirm_delete": entry.id, "entry_title": entry.title},
        )

    def confirm_delete(self, entry_id: str) -> ExecutionResult:
        """执行已确认的删除。"""
        entry = self.repo.get(entry_id)
        if not entry:
            return ExecutionResult(
                success=False,
                message=f"条目 {entry_id} 不存在或已删除",
            )
        title = entry.title
        self.repo.delete(entry_id)
        self.audit.log("delete", entry_id, {"title": title})
        return ExecutionResult(
            success=True,
            message=f"已删除: {title}",
        )

    def _handle_list(self, intent: ParsedIntent) -> ExecutionResult:
        """处理列表操作。"""
        if intent.project:
            entries = self.repo.search(project=intent.project)
        else:
            entries = self.repo.list_all()

        projects = self.repo.list_projects()

        self.audit.log("list", details={
            "project": intent.project,
            "count": len(entries),
        })

        return ExecutionResult(
            success=True,
            message=f"共 {len(entries)} 条记录，{len(projects)} 个项目",
            data={
                "entries": [e.model_dump(mode="json") for e in entries],
                "projects": projects,
            },
        )

    def _handle_gen_password(self, intent: ParsedIntent) -> ExecutionResult:
        """处理密码生成。"""
        length = 16
        if intent.data and "length" in intent.data:
            length = int(intent.data["length"])
        password = PasswordGenerator.generate(length=length)
        self.clipboard.copy(password)

        return ExecutionResult(
            success=True,
            message=f"已生成 {length} 位密码（已复制到剪贴板）",
            data={"password": password, "length": length},
            copy_to_clipboard=password,
        )

    def _handle_export(self, intent: ParsedIntent) -> ExecutionResult:
        """处理导出操作。"""
        from pathlib import Path
        path = Path("devkey_export.json")
        if intent.data and "path" in intent.data:
            path = Path(intent.data["path"])

        vault = VaultFile(entries=self.repo.list_all())
        if export_vault(vault, path):
            return ExecutionResult(
                success=True,
                message=f"数据已导出到: {path}",
            )
        return ExecutionResult(success=False, message="导出失败")

    def _handle_import(self, intent: ParsedIntent) -> ExecutionResult:
        """处理导入操作。"""
        if not intent.data or "path" not in intent.data:
            return ExecutionResult(
                success=False,
                message="请指定导入文件路径",
            )
        from pathlib import Path
        path = Path(intent.data["path"])
        vault = import_vault(path)
        if vault:
            for entry in vault.entries:
                self.repo.add(entry)
            return ExecutionResult(
                success=True,
                message=f"已导入 {len(vault.entries)} 条记录",
            )
        return ExecutionResult(success=False, message="导入失败")

    def _handle_backup(self, intent: ParsedIntent) -> ExecutionResult:
        """处理备份操作。"""
        path = self.backup_manager.create_backup()
        if path:
            return ExecutionResult(
                success=True,
                message=f"备份已创建: {path}",
            )
        return ExecutionResult(success=False, message="备份失败")

    def _handle_help(self, intent: ParsedIntent) -> ExecutionResult:
        """处理帮助请求。"""
        help_text = """DevKey Manager 使用帮助：

自然语言交互：
  - "存储 xx 项目的环境变量: export A=1"
  - "查询 xx 项目的账号密码"
  - "列出所有项目"
  - "生成一个16位密码"

斜杠命令：
  /help        显示此帮助
  /list [项目] 列出条目
  /search 关键词 搜索条目
  /provider    查看/切换 LLM 提供者
  /config      查看配置
  /lock        锁定会话
  /unlock      解锁会话
  /backup      创建备份
  /export      导出数据
  /password [长度] 生成密码
  /quit        退出"""
        return ExecutionResult(success=True, message=help_text)

    def _handle_chitchat(self, intent: ParsedIntent) -> ExecutionResult:
        """处理闲聊。"""
        return ExecutionResult(
            success=True,
            message=intent.reply or "你好！我可以帮你管理开发密钥和环境变量。输入 /help 查看帮助。",
        )

    def _handle_unknown(self, intent: ParsedIntent) -> ExecutionResult:
        """处理未知意图。"""
        return ExecutionResult(
            success=False,
            message="无法识别的操作。输入 /help 查看帮助。",
        )

    @staticmethod
    def _auto_title(intent: ParsedIntent) -> str:
        """根据意图自动生成标题。"""
        parts = []
        if intent.project:
            parts.append(intent.project)
        if intent.entry_type:
            type_names = {
                "env_var": "环境变量",
                "credential": "账号密码",
                "api_key": "API密钥",
                "ssh_key": "SSH密钥",
                "connection": "连接配置",
                "note": "笔记",
            }
            parts.append(type_names.get(intent.entry_type, intent.entry_type))
        return " ".join(parts) if parts else "未命名条目"

    @staticmethod
    def _extract_clipboard_text(entry: VaultEntry) -> Optional[str]:
        """从条目中提取适合复制到剪贴板的文本。"""
        if entry.entry_type == EntryType.ENV_VAR:
            lines = entry.data.get("lines", [])
            if isinstance(lines, list):
                return "\n".join(lines)
        elif entry.entry_type == EntryType.CREDENTIAL:
            return entry.data.get("password", "")
        elif entry.entry_type == EntryType.API_KEY:
            return entry.data.get("key_value", "")
        elif entry.entry_type == EntryType.CONNECTION:
            return entry.data.get("connection_string", "")
        return None

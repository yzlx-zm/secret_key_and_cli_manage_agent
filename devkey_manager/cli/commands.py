"""斜杠命令处理"""

from typing import Callable, Optional

from rich.console import Console
from rich.table import Table

from ..store.models import ExecutionResult
from ..store.repository import VaultRepository
from ..store.search import SearchEngine
from ..llm.router import LLMRouter
from ..utils.backup import BackupManager
from ..utils.password_gen import PasswordGenerator
from ..utils.audit import AuditLogger
from ..config.settings import Settings
from ..crypto.session import SessionManager
from ..crypto.encryptor import VaultEncryptor

console = Console()


class CommandHandler:
    """处理斜杠命令。"""

    def __init__(
        self,
        repo: VaultRepository,
        search_engine: SearchEngine,
        router: LLMRouter,
        session: SessionManager,
        settings: Settings,
        backup_manager: BackupManager,
        audit: AuditLogger,
        clipboard_copy: Callable[[str], bool],
        encryptor: VaultEncryptor,
    ):
        self.repo = repo
        self.search_engine = search_engine
        self.router = router
        self.session = session
        self.settings = settings
        self.backup_manager = backup_manager
        self.audit = audit
        self.clipboard_copy = clipboard_copy
        self.executor = None  # 延迟设置，避免循环依赖

    def handle(self, command: str) -> Optional[ExecutionResult]:
        """
        处理斜杠命令。

        Returns:
            ExecutionResult 或 None（命令由内部处理）
        """
        parts = command.strip().split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        handlers = {
            "/help": self._cmd_help,
            "/note": self._cmd_note,
            "/list": self._cmd_list,
            "/search": self._cmd_search,
            "/config": self._cmd_config,
            "/provider": self._cmd_provider,
            "/lock": self._cmd_lock,
            "/unlock": self._cmd_unlock,
            "/backup": self._cmd_backup,
            "/export": self._cmd_export,
            "/password": self._cmd_password,
            "/audit": self._cmd_audit,
            "/chpasswd": self._cmd_chpasswd,
            "/addmodel": self._cmd_addmodel,
            "/confirm_delete": self._cmd_confirm_delete,
        }

        handler = handlers.get(cmd)
        if handler:
            return handler(args)
        return ExecutionResult(
            success=False,
            message=f"未知命令: {cmd}。输入 /help 查看帮助。",
        )

    def _cmd_help(self, args: str) -> ExecutionResult:
        return ExecutionResult(
            success=True,
            message="""可用命令：

  快速存储（推荐多行内容用这个）:
    /note <项目名> <标题>   输入多行文本，空行结束并保存
    示例: /note SL510 WiFi debug指令
          (然后粘贴内容，输入空行结束)

  多行输入（粘贴整段文本）:
    输入 ''' 开始，再输入 ''' 结束

  自然语言:
    "存储 xx 项目环境变量: export A=1"
    "查询 xx 项目的所有信息"
    "列出所有项目"
    "生成一个16位密码"

  斜杠命令:
    /help              显示此帮助
    /note <项目> <标题> 存储多行笔记/指令（/end 结束）
    /list [项目]       列出所有条目或指定项目的条目
    /search 关键词      搜索条目
    /config            查看当前配置
    /provider          查看 LLM 提供者列表
    /provider <名称>   切换 LLM 提供者
    /addmodel          添加自定义 AI 模型 (如 DeepSeek)
    /chpasswd          修改主密码
    /lock              锁定会话（需要重新输入密码）
    /unlock            解锁会话
    /backup            创建备份
    /export [路径]      导出数据到 JSON 文件
    /password [长度]    生成随机密码
    /audit             查看最近操作记录
    /quit              退出程序""",
        )

    def _cmd_note(self, args: str) -> ExecutionResult:
        """
        存储多行笔记/指令。
        用法: /note <项目名> <标题>
        然后输入多行内容，输入 /end 结束保存。
        """
        # 解析参数: 项目名 + 标题
        parts = args.strip().split(maxsplit=1)
        if len(parts) < 1:
            return ExecutionResult(
                success=False,
                message="用法: /note <项目名> <标题>\n"
                        "示例: /note SL510 WiFi debug指令",
            )
        project = parts[0]
        title = parts[1] if len(parts) > 1 else f"{project} 笔记"

        console.print(f"[bold]存储到项目:[/bold] {project}")
        console.print(f"[bold]标题:[/bold] {title}")
        console.print("[dim]请输入内容，输入 /end 结束保存（支持空行）：[/dim]")

        lines = []
        while True:
            try:
                line = input("... ")
            except (KeyboardInterrupt, EOFError):
                break
            # /end 结束输入
            if line.strip() == "/end":
                break
            lines.append(line)

        if not lines:
            return ExecutionResult(success=False, message="内容为空，已取消")

        content = "\n".join(lines)
        from ..store.models import VaultEntry, EntryType

        entry = VaultEntry(
            entry_type=EntryType.NOTE,
            title=title,
            project=project,
            tags=[project.lower(), "指令"],
            data={"content": content},
        )
        entry_id = self.repo.add(entry)
        self.audit.log("store", entry_id, {
            "title": title,
            "project": project,
            "type": "note",
            "lines": len(lines),
        })

        return ExecutionResult(
            success=True,
            message=f"已存储: {title} ({len(lines)} 行)",
            data={"id": entry_id, "title": title, "project": project,
                  "type": "note", "lines": len(lines)},
        )

    def _cmd_list(self, args: str) -> ExecutionResult:
        project = args.strip() if args else None
        entries = self.repo.search(project=project)
        projects = self.repo.list_projects()
        return ExecutionResult(
            success=True,
            message=f"共 {len(entries)} 条记录",
            data={
                "entries": [e.model_dump(mode="json") for e in entries],
                "projects": projects,
            },
        )

    def _cmd_search(self, args: str) -> ExecutionResult:
        if not args:
            return ExecutionResult(
                success=False, message="请输入搜索关键词"
            )
        entries = self.repo.search(query=args)
        results = self.search_engine.search(entries, args)
        if not results:
            return ExecutionResult(
                success=True, message="未找到匹配结果", data=[]
            )
        sorted_entries = [e for e, _ in results]
        return ExecutionResult(
            success=True,
            message=f"找到 {len(sorted_entries)} 条结果",
            data=[e.model_dump(mode="json") for e in sorted_entries],
        )

    def _cmd_config(self, args: str) -> ExecutionResult:
        config = self.settings.config
        lines = [
            f"活跃 LLM: {config.llm.get('active_provider', 'ollama')}",
            f"自动锁定: {config.session.get('auto_lock_minutes', 15)} 分钟",
            f"剪贴板清除: {config.session.get('clipboard_clear_seconds', 30)} 秒",
        ]
        providers = config.llm.get("providers", {})
        for name, cfg in providers.items():
            api_key = cfg.get("api_key")
            key_status = "已配置" if api_key else "未配置"
            base_url = cfg.get("base_url", "")
            url_info = f", url: {base_url}" if base_url else ""
            lines.append(f"  {name}: {cfg.get('model', '?')} (Key: {key_status}{url_info})")

        return ExecutionResult(success=True, message="\n".join(lines))

    def _cmd_provider(self, args: str) -> ExecutionResult:
        providers = self.router.list_providers()
        if not args:
            table = Table(title="LLM 提供者")
            table.add_column("名称")
            table.add_column("模型")
            table.add_column("状态")
            table.add_column("活跃")
            for p in providers:
                status = "[green]可用[/green]" if p["available"] else "[red]不可用[/red]"
                active = "[bold]*[/bold]" if p["active"] else ""
                table.add_row(p["name"], p["model"], status, active)
            console.print(table)
            return ExecutionResult(
                success=True,
                message=f"当前: {self.router.active_name}\n"
                        f"切换: /provider <名称>\n"
                        f"添加: /addmodel",
            )

        name = args.strip().lower()
        if self.router.switch_provider(name):
            self.settings.set_active_provider(name)
            return ExecutionResult(
                success=True, message=f"已切换到: {name}"
            )
        available = ", ".join(p["name"] for p in providers)
        return ExecutionResult(
            success=False,
            message=f"未知的提供者: {name}。可用: {available}",
        )

    def _cmd_addmodel(self, args: str) -> ExecutionResult:
        """交互式添加自定义 AI 模型。"""
        console.print("[bold]添加自定义 AI 模型[/bold]")
        console.print("支持任何 OpenAI 兼容接口（DeepSeek、Qwen、GLM 等）\n")

        try:
            name = input("  提供者名称 (如 deepseek): ").strip()
            if not name:
                return ExecutionResult(success=False, message="名称不能为空")

            api_key = input("  API Key: ").strip()
            base_url = input("  API 地址 (如 https://api.deepseek.com): ").strip()
            model = input("  模型名称 (如 deepseek-chat): ").strip()
        except (KeyboardInterrupt, EOFError):
            return ExecutionResult(success=False, message="已取消")

        name = name.lower()
        if not all([api_key, base_url, model]):
            return ExecutionResult(success=False, message="所有字段都必须填写")

        # 添加到路由器
        self.router.add_provider(
            name=name,
            api_key=api_key.strip(),
            model=model.strip(),
            base_url=base_url.strip(),
        )

        # 持久化到配置文件
        self.settings.update_llm_provider(
            provider_name=name,
            api_key=api_key.strip(),
            model=model.strip(),
            base_url=base_url.strip(),
        )

        console.print(f"\n[green]已添加模型: {name} ({model})[/green]")

        # 询问是否立即切换
        try:
            switch = input("  是否立即切换到此模型? [y/N]: ").strip().lower()
            if switch in ("y", "yes"):
                self.router.switch_provider(name)
                self.settings.set_active_provider(name)
                return ExecutionResult(
                    success=True,
                    message=f"已添加并切换到: {name} ({model})",
                )
        except (KeyboardInterrupt, EOFError):
            pass

        return ExecutionResult(
            success=True,
            message=f"已添加: {name} ({model})。使用 '/provider {name}' 切换。",
        )

    def _cmd_chpasswd(self, args: str) -> ExecutionResult:
        """修改主密码。"""
        import getpass

        console.print("[bold]修改主密码[/bold]")

        try:
            old_pass = getpass.getpass("  当前密码: ")
            new_pass = getpass.getpass("  新密码: ")
            confirm = getpass.getpass("  确认新密码: ")
        except (KeyboardInterrupt, EOFError):
            return ExecutionResult(success=False, message="已取消")

        if not old_pass or not new_pass:
            return ExecutionResult(success=False, message="密码不能为空")
        if new_pass != confirm:
            return ExecutionResult(success=False, message="两次输入的新密码不一致")

        try:
            # 验证旧密码
            self.encryptor.decrypt(old_pass)
            # 更换密码
            self.encryptor.change_password(old_pass, new_pass)
            # 更新会话密钥
            new_key = self.encryptor.derive_key_from_vault(new_pass)
            self.session.lock()
            self.session.unlock(new_key)
            self.repo.clear_cache()
            return ExecutionResult(success=True, message="主密码已修改")
        except ValueError:
            return ExecutionResult(success=False, message="当前密码错误")
        except Exception as e:
            return ExecutionResult(success=False, message=f"修改失败: {e}")

    def _cmd_lock(self, args: str) -> ExecutionResult:
        self.session.lock()
        self.repo.clear_cache()
        return ExecutionResult(success=True, message="会话已锁定")

    def _cmd_unlock(self, args: str) -> ExecutionResult:
        if self.session.is_unlocked():
            return ExecutionResult(success=True, message="会话已处于解锁状态")
        return ExecutionResult(
            success=False,
            message="请输入主密码解锁（系统会自动提示）",
        )

    def _cmd_backup(self, args: str) -> ExecutionResult:
        path = self.backup_manager.create_backup()
        if path:
            return ExecutionResult(success=True, message=f"备份已创建: {path}")
        return ExecutionResult(success=False, message="备份失败")

    def _cmd_export(self, args: str) -> ExecutionResult:
        from pathlib import Path
        from ..utils.import_export import export_vault
        from ..store.models import VaultFile

        path = Path(args.strip()) if args else Path("devkey_export.json")
        vault = VaultFile(entries=self.repo.list_all())
        if export_vault(vault, path):
            return ExecutionResult(success=True, message=f"数据已导出到: {path}")
        return ExecutionResult(success=False, message="导出失败")

    def _cmd_password(self, args: str) -> ExecutionResult:
        length = 16
        if args:
            try:
                length = int(args.strip())
            except ValueError:
                pass
        password = PasswordGenerator.generate(length=length)
        self.clipboard_copy(password)
        return ExecutionResult(
            success=True,
            message=f"已生成 {length} 位密码（已复制到剪贴板）",
            data={"password": password, "length": length},
            copy_to_clipboard=password,
        )

    def _cmd_audit(self, args: str) -> ExecutionResult:
        records = self.audit.query_recent(20)
        if not records:
            return ExecutionResult(success=True, message="暂无操作记录")

        table = Table(title="最近操作")
        table.add_column("时间", width=19)
        table.add_column("操作")
        table.add_column("条目ID")
        table.add_column("详情")
        for r in records:
            details = r.get("details", {})
            detail_str = ", ".join(f"{k}={v}" for k, v in details.items()) if details else "-"
            table.add_row(
                r.get("timestamp", "")[:19],
                r.get("action", ""),
                r.get("entry_id", "-") or "-",
                detail_str[:50],
            )
        console.print(table)
        return ExecutionResult(success=True, message="")

    def _cmd_confirm_delete(self, args: str) -> ExecutionResult:
        """确认删除条目。"""
        entry_id = args.strip()
        if not entry_id:
            return ExecutionResult(
                success=False,
                message="用法: /confirm_delete <条目ID>",
            )
        if not self.executor:
            return ExecutionResult(
                success=False,
                message="系统错误：执行器未初始化",
            )
        return self.executor.confirm_delete(entry_id)

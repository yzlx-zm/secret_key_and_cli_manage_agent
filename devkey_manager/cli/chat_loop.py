"""交互式对话主循环"""

import getpass
from pathlib import Path
from typing import Optional

from rich.console import Console

from ..agent.intent import IntentDetector
from ..agent.executor import Executor
from ..store.repository import VaultRepository
from ..store.search import SearchEngine
from ..llm.router import LLMRouter
from ..crypto.session import SessionManager
from ..crypto.encryptor import VaultEncryptor
from ..crypto.key_derivation import derive_key
from ..config.settings import Settings
from ..utils.backup import BackupManager
from ..utils.audit import AuditLogger
from ..utils.clipboard import ClipboardManager
from ..utils.password_gen import PasswordGenerator
from ..store.models import ExecutionResult
from .commands import CommandHandler
from .display import (
    console,
    show_banner,
    show_prompt,
    show_result,
    show_info,
    show_error,
)


class ChatLoop:
    """主交互式对话循环。

    使用 Python 内置 input() 避免 Windows 上 prompt_toolkit
    is_password=True 后终端回显状态不恢复的问题。
    """

    def __init__(
        self,
        encryptor: VaultEncryptor,
        session: SessionManager,
        router: LLMRouter,
        settings: Settings,
        data_dir: Path,
    ):
        self.encryptor = encryptor
        self.session = session
        self.router = router
        self.settings = settings
        self.data_dir = data_dir

        # 初始化子模块
        self.audit = AuditLogger(data_dir / "audit.log")
        self.clipboard = ClipboardManager(
            clear_seconds=settings.config.session.get("clipboard_clear_seconds", 30)
        )
        self.repo = VaultRepository(encryptor, session)
        self.search_engine = SearchEngine()
        self.backup_manager = BackupManager(
            encryptor.vault_path, data_dir / "backups"
        )
        self.detector = IntentDetector(router)
        self.executor = Executor(
            repo=self.repo,
            search_engine=self.search_engine,
            clipboard=self.clipboard,
            password_gen=PasswordGenerator,
            audit=self.audit,
            backup_manager=self.backup_manager,
        )
        self.cmd_handler = CommandHandler(
            repo=self.repo,
            search_engine=self.search_engine,
            router=self.router,
            session=self.session,
            settings=self.settings,
            backup_manager=self.backup_manager,
            audit=self.audit,
            clipboard_copy=self.clipboard.copy,
            encryptor=self.encryptor,
        )
        # 设置双向引用
        self.cmd_handler.executor = self.executor

    def run(self) -> None:
        """启动对话循环。"""
        show_banner()

        # 解锁会话
        if not self._ensure_unlocked():
            return

        console.print("[dim]输入自然语言或 /help 查看帮助。输入 /quit 退出。[/dim]")
        console.print("[dim]输入自然语言或 /help 查看帮助。输入 /quit 退出。[/dim]")
        console.print("[dim]存储多行文本: /note <项目> <标题> 然后粘贴内容，/end 结束[/dim]")
        console.print()

        while True:
            try:
                provider = self.router.active_name
                user_input = input(show_prompt(provider))
            except KeyboardInterrupt:
                console.print()
                continue
            except EOFError:
                self._handle_exit()
                break

            user_input = user_input.strip()
            if not user_input:
                continue

            # 检查会话是否超时
            if not self.session.is_unlocked():
                console.print("[yellow]会话已超时，请重新输入主密码。[/yellow]")
                if not self._ensure_unlocked():
                    break
                continue

            # 退出命令
            if user_input.lower() in ("/quit", "/exit", "quit", "exit"):
                self._handle_exit()
                break

            # 多行输入模式：用 ''' 包裹
            if user_input == "'''":
                user_input = self._read_multiline()
                if not user_input:
                    continue

            # 斜杠命令
            if user_input.startswith("/"):
                result = self.cmd_handler.handle(user_input)
                if result:
                    show_result(result)
                continue

            # 自然语言处理
            self._process_natural_language(user_input)

    def _read_multiline(self) -> str:
        """读取多行输入，直到遇到 ''' 结束。"""
        console.print("[dim]多行输入模式（输入 ''' 结束）:[/dim]")
        lines = []
        while True:
            try:
                line = input("... ")
            except KeyboardInterrupt:
                console.print("[dim]已取消多行输入[/dim]")
                return ""
            except EOFError:
                break
            if line.strip() == "'''":
                break
            lines.append(line)
        return "\n".join(lines)

    def _process_natural_language(self, user_input: str) -> None:
        """处理自然语言输入。"""
        show_info("思考中...")

        try:
            intent = self.detector.detect(user_input)
            result = self.executor.execute(intent)
            show_result(result)
        except Exception as e:
            show_error(f"处理失败: {e}")

    def _ensure_unlocked(self) -> bool:
        """确保会话已解锁，未解锁时提示输入密码。"""
        if self.session.is_unlocked():
            return True

        console.print("[bold]请输入主密码解锁仓库[/bold]")
        for attempt in range(3):
            try:
                password = getpass.getpass("主密码: ")
            except (KeyboardInterrupt, EOFError):
                return False

            if not password:
                continue

            try:
                # 如果仓库不存在，这是首次使用 - 创建新仓库
                if not self.encryptor.is_vault_exists():
                    fernet_key, _ = derive_key(password)
                    self.session.unlock(fernet_key)
                    # 创建空的加密仓库
                    from ..store.models import VaultFile
                    vault = VaultFile()
                    self.repo._save_as_new(password, vault)
                    # 重新加载到缓存
                    self.repo.clear_cache()
                    console.print("[green]新仓库已创建并解锁[/green]")
                    return True

                # 验证密码 - 尝试解密
                data = self.encryptor.decrypt(password)
                # 使用文件中的 salt 派生密钥（确保与会话操作一致）
                fernet_key = self.encryptor.derive_key_from_vault(password)
                self.session.unlock(fernet_key)
                self.repo.clear_cache()
                console.print("[green]仓库已解锁[/green]")
                return True
            except ValueError:
                console.print(f"[red]密码错误 (尝试 {attempt + 1}/3)[/red]")
            except Exception as e:
                console.print(f"[red]解锁失败: {e}[/red]")
                return False

        console.print("[red]密码错误次数过多，程序退出[/red]")
        return False

    def _handle_exit(self) -> None:
        """处理退出。"""
        self.session.lock()
        console.print("[dim]再见！数据已安全保存。[/dim]")

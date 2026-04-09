"""DevKey Manager 主入口 - 参数解析、设置向导、启动"""

import argparse
import getpass
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from .store.models import AppConfig
from .config.settings import Settings
from .config.provider_config import ProviderConfig
from .crypto.encryptor import VaultEncryptor
from .crypto.session import SessionManager
from .crypto.key_derivation import derive_key
from .llm.router import LLMRouter
from .cli.chat_loop import ChatLoop

console = Console()

# 默认数据目录
DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"


def get_data_dir() -> Path:
    """获取数据目录。"""
    # 优先使用可执行文件旁边的 data 目录（打包后）
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "data"
    return DEFAULT_DATA_DIR


def _input(prompt: str, default: str = "") -> str:
    """安全的 input 封装，支持默认值。"""
    try:
        if default:
            result = input(f"{prompt}")
            return result.strip() if result.strip() else default
        return input(prompt).strip()
    except (KeyboardInterrupt, EOFError):
        raise


def setup_wizard(settings: Settings) -> bool:
    """首次运行设置向导。"""
    console.print(Panel(
        "[bold cyan]DevKey Manager - 初始设置[/bold cyan]\n\n"
        "检测到这是首次运行，需要进行初始配置。",
        border_style="cyan",
    ))

    # 步骤1: 创建主密码
    console.print("\n[bold]步骤 1: 创建主密码[/bold]")
    console.print("此密码将保护所有存储的凭证，请务必记住。")

    for _ in range(3):
        try:
            password = getpass.getpass("  输入主密码: ")
            confirm = getpass.getpass("  确认主密码: ")
        except (KeyboardInterrupt, EOFError):
            return False

        if not password:
            console.print("[red]  密码不能为空[/red]")
            continue
        if password != confirm:
            console.print("[red]  两次输入不一致，请重试[/red]")
            continue
        break
    else:
        console.print("[red]密码设置失败[/red]")
        return False

    # 步骤2: 配置 LLM
    console.print("\n[bold]步骤 2: 配置 LLM 提供者[/bold]")
    console.print("  [1] Ollama (本地运行，免费推荐)")
    console.print("  [2] OpenAI (需要 API Key)")
    console.print("  [3] Claude (需要 API Key)")
    console.print("  [4] 自定义 (DeepSeek / 其他 OpenAI 兼容接口)")

    try:
        choice = _input("  选择 [1]: ", default="1")
    except (KeyboardInterrupt, EOFError):
        return False

    choice_map = {"1": "ollama", "2": "openai", "3": "claude", "4": "custom"}
    provider_name = choice_map.get(choice.strip(), "ollama")
    config = ProviderConfig.get_default_providers()

    if provider_name == "ollama":
        provider_cfg = config["providers"]["ollama"]
        try:
            model = _input("  Ollama 模型 [qwen2.5:7b]: ", default="qwen2.5:7b")
            base_url = _input(
                "  Ollama 地址 [http://localhost:11434]: ",
                default="http://localhost:11434",
            )
        except (KeyboardInterrupt, EOFError):
            return False
        provider_cfg["model"] = model
        provider_cfg["base_url"] = base_url

        # 测试连接
        console.print("  检查 Ollama 连接...", end=" ")
        try:
            import urllib.request
            req = urllib.request.Request(f"{base_url}/api/tags")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    console.print("[green]OK[/green]")
                else:
                    console.print("[yellow]连接异常[/yellow]")
        except Exception:
            console.print("[yellow]无法连接 (请确认 Ollama 已启动)[/yellow]")

    elif provider_name == "openai":
        provider_cfg = config["providers"]["openai"]
        try:
            api_key = _input("  OpenAI API Key: ")
            model = _input("  模型 [gpt-4o-mini]: ", default="gpt-4o-mini")
        except (KeyboardInterrupt, EOFError):
            return False
        provider_cfg["api_key"] = api_key
        provider_cfg["model"] = model

    elif provider_name == "claude":
        provider_cfg = config["providers"]["claude"]
        try:
            api_key = _input("  Claude API Key: ")
            model = _input("  模型 [claude-sonnet-4-6]: ", default="claude-sonnet-4-6")
        except (KeyboardInterrupt, EOFError):
            return False
        provider_cfg["api_key"] = api_key
        provider_cfg["model"] = model

    elif provider_name == "custom":
        try:
            custom_name = _input("  提供者名称 (如 deepseek): ", default="deepseek")
            api_key = _input("  API Key: ")
            base_url = _input("  API 地址 (如 https://api.deepseek.com): ")
            model = _input("  模型名称 (如 deepseek-chat): ")
        except (KeyboardInterrupt, EOFError):
            return False

        if not custom_name.strip():
            custom_name = "custom"
        config["providers"][custom_name] = {
            "api_key": api_key,
            "model": model,
            "base_url": base_url,
            "temperature": 0.3,
            "max_tokens": 1024,
        }
        provider_name = custom_name

    # 保存配置
    config["active_provider"] = provider_name
    app_config = AppConfig(llm=config)
    settings.save(app_config)

    # 创建加密仓库
    data_dir = settings.data_dir
    encryptor = VaultEncryptor(data_dir / "vault.dat")
    from .store.models import VaultFile
    vault = VaultFile()
    encryptor.encrypt(vault.model_dump(mode="json"), password)

    console.print("\n[green]设置完成！正在启动 DevKey Manager...[/green]\n")
    return True


def main() -> None:
    """主入口函数。"""
    parser = argparse.ArgumentParser(
        description="DevKey Manager - LLM驱动的开发密钥管理器"
    )
    parser.add_argument(
        "--setup", action="store_true",
        help="重新运行设置向导",
    )
    parser.add_argument(
        "--provider", type=str,
        help="指定 LLM 提供者 (openai/claude/ollama)",
    )
    parser.add_argument(
        "--data-dir", type=str,
        help="数据目录路径",
    )
    args = parser.parse_args()

    data_dir = Path(args.data_dir) if args.data_dir else get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)

    settings = Settings(data_dir)
    encryptor = VaultEncryptor(data_dir / "vault.dat")

    # 首次运行或指定 --setup 时进入设置向导
    if args.setup or not encryptor.is_vault_exists():
        if not setup_wizard(settings):
            sys.exit(1)
        # 重新加载配置
        settings = Settings(data_dir)

    # 命令行指定提供者
    if args.provider:
        settings.set_active_provider(args.provider)

    # 初始化组件
    config = settings.config
    session_timeout = config.session.get("auto_lock_minutes", 15)
    session = SessionManager(timeout_minutes=session_timeout)

    router = LLMRouter(config.llm)

    # 启动对话循环
    chat = ChatLoop(
        encryptor=encryptor,
        session=session,
        router=router,
        settings=settings,
        data_dir=data_dir,
    )
    chat.run()


if __name__ == "__main__":
    main()

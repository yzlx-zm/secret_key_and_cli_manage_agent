"""Rich 终端格式化输出"""

from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown
from rich.text import Text

from ..store.models import EntryType, ExecutionResult

console = Console()


def show_banner() -> None:
    """显示欢迎横幅。"""
    banner = Text()
    banner.append("DevKey Manager", style="bold cyan")
    banner.append(" v0.1.0\n", style="dim")
    banner.append("LLM 驱动的开发密钥管理器", style="dim")
    console.print(Panel(banner, border_style="cyan", padding=(1, 2)))
    console.print()


def show_prompt(provider: str = "") -> str:
    """返回纯文本提示符（prompt_toolkit 兼容）。"""
    if provider:
        return f"devkey({provider})> "
    return "devkey> "


def show_result(result: ExecutionResult) -> None:
    """格式化显示执行结果。"""
    if not result.success:
        console.print(Panel(
            f"[red]{result.message}[/red]",
            title="错误",
            border_style="red",
        ))
        return

    data = result.data

    # 存储结果
    if isinstance(data, dict) and "id" in data:
        table = Table(show_header=False, border_style="green")
        table.add_column("字段", style="bold")
        table.add_column("值")
        for key, val in data.items():
            table.add_row(str(key), str(val))
        console.print(Panel(table, title="[green]已存储[/green]", border_style="green"))

    # 查询结果
    elif isinstance(data, list) and data:
        for entry_data in data:
            _show_entry(entry_data, result.copy_to_clipboard)
        if result.copy_to_clipboard:
            console.print("[dim]  [已复制到剪贴板 - 30秒后自动清除][/dim]")

    # 列表结果
    elif isinstance(data, dict) and "entries" in data:
        entries = data["entries"]
        projects = data.get("projects", [])
        if projects:
            console.print(f"[bold]项目列表:[/bold] {', '.join(projects)}")
        if entries:
            # 先显示摘要表
            table = Table(show_header=True, border_style="blue")
            table.add_column("ID", style="dim", width=12)
            table.add_column("标题", style="bold")
            table.add_column("类型")
            table.add_column("项目")
            table.add_column("标签")
            table.add_column("更新时间")
            for e in entries:
                tags = ", ".join(e.get("tags", []))
                table.add_row(
                    e.get("id", ""),
                    e.get("title", ""),
                    _type_display(e.get("entry_type", "")),
                    e.get("project", "-"),
                    tags or "-",
                    _format_time(e.get("updated_at", "")),
                )
            console.print(table)

            # 再逐条显示详细内容
            console.print()
            for e in entries:
                _show_entry(e)
        else:
            console.print("[dim]暂无条目[/dim]")

    # 密码生成
    elif isinstance(data, dict) and "password" in data:
        console.print(Panel(
            f"[bold]{data['password']}[/bold]",
            title="[green]生成密码[/green]",
            subtitle=f"{data.get('length', 16)} 位 | 已复制到剪贴板",
            border_style="green",
        ))

    # 其他结果
    else:
        console.print(Panel(result.message, border_style="green"))

    console.print()


def _show_entry(entry_data: dict, clipboard_text: Optional[str] = None) -> None:
    """显示单条目详情。"""
    lines = []
    entry_type = entry_data.get("entry_type", "note")
    lines.append(f"[bold]{entry_data.get('title', '未命名')}[/bold]")
    lines.append(f"  项目: {entry_data.get('project', '-')}")
    lines.append(f"  类型: {_type_display(entry_type)}")

    tags = entry_data.get("tags", [])
    if tags:
        lines.append(f"  标签: {', '.join(tags)}")

    lines.append("")

    data = entry_data.get("data", {})
    if entry_type == "env_var":
        for line in data.get("lines", []):
            lines.append(f"  [cyan]{line}[/cyan]")
    elif entry_type == "credential":
        if "username" in data:
            lines.append(f"  用户名: [bold]{data['username']}[/bold]")
        if "password" in data:
            lines.append(f"  密码: [dim]********[/dim]")
        if "url" in data:
            lines.append(f"  地址: {data['url']}")
    elif entry_type == "api_key":
        if "key_name" in data:
            lines.append(f"  名称: {data['key_name']}")
        if "key_value" in data:
            lines.append(f"  密钥: [dim]********[/dim]")
    elif entry_type == "note":
        content = data.get("content", "")
        if content:
            lines.append(f"  {content}")
    else:
        for k, v in data.items():
            lines.append(f"  {k}: {v}")

    console.print(Panel(
        "\n".join(lines),
        border_style="blue",
    ))


def show_info(message: str) -> None:
    """显示信息消息。"""
    console.print(f"[dim]{message}[/dim]")


def show_error(message: str) -> None:
    """显示错误消息。"""
    console.print(f"[red]错误: {message}[/red]")


def show_success(message: str) -> None:
    """显示成功消息。"""
    console.print(f"[green]{message}[/green]")


def _type_display(entry_type: str) -> str:
    """条目类型的中文显示名。"""
    names = {
        "env_var": "环境变量",
        "credential": "账号密码",
        "api_key": "API密钥",
        "ssh_key": "SSH密钥",
        "connection": "连接配置",
        "note": "笔记",
    }
    return names.get(entry_type, entry_type)


def _format_time(time_str: str) -> str:
    """格式化时间显示。"""
    if not time_str:
        return "-"
    try:
        # 截取到分钟
        return time_str[:16].replace("T", " ")
    except Exception:
        return time_str

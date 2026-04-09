"""意图识别模块 - 使用 LLM 解析自然语言为结构化意图"""

import json
import re
from typing import Optional

from ..llm.router import LLMRouter
from ..store.models import ParsedIntent, ActionType
from ..llm.errors import LLMError
from .prompts import INTENT_SYSTEM_PROMPT
from ..utils.logger import setup_logger

logger = setup_logger("devkey.intent")


class IntentDetector:
    """使用 LLM 将自然语言转换为结构化意图。"""

    def __init__(self, llm_router: LLMRouter):
        self.router = llm_router

    def detect(self, user_input: str, context: Optional[str] = None) -> ParsedIntent:
        """
        检测用户输入的意图。

        Args:
            user_input: 用户自然语言输入
            context: 可选的上下文信息

        Returns:
            ParsedIntent 结构化意图
        """
        # 构建用户 prompt
        user_prompt = user_input
        if context:
            user_prompt = f"[上下文: {context}]\n{user_input}"

        try:
            response = self.router.generate_with_fallback(
                system_prompt=INTENT_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                max_tokens=512,
                temperature=0.1,  # 低温度以确保稳定的 JSON 输出
            )
            return self._parse_response(response, user_input)
        except LLMError as e:
            logger.warning(f"LLM 意图检测失败，回退到规则匹配: {e}")
            return self._rule_based_fallback(user_input)

    def _parse_response(self, response: str, original_input: str) -> ParsedIntent:
        """解析 LLM 返回的 JSON 响应。"""
        # 尝试提取 JSON
        json_str = self._extract_json(response)
        if not json_str:
            logger.warning(f"无法从 LLM 响应中提取 JSON: {response[:100]}")
            return self._rule_based_fallback(original_input)

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}")
            return self._rule_based_fallback(original_input)

        # 验证并转换 action
        action_str = data.get("action", "chitchat")
        try:
            action = ActionType(action_str)
        except ValueError:
            action = ActionType.CHITCHAT

        return ParsedIntent(
            action=action,
            entry_type=data.get("entry_type"),
            project=data.get("project"),
            title=data.get("title"),
            tags=data.get("tags", []),
            data=data.get("data"),
            search_query=data.get("search_query"),
            confidence=data.get("confidence", 0.5),
            reply=data.get("reply", ""),
        )

    @staticmethod
    def _extract_json(text: str) -> Optional[str]:
        """从文本中提取 JSON 块。"""
        # 尝试提取 ```json ... ``` 代码块
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
        if match:
            return match.group(1).strip()

        # 尝试直接找 JSON 对象
        match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
        if match:
            return match.group(0)

        return None

    @staticmethod
    def _rule_based_fallback(user_input: str) -> ParsedIntent:
        """当 LLM 不可用时的基于规则的回退方案。"""
        text = user_input.lower()

        # 查询关键词
        query_keywords = ["查询", "查找", "是什么", "多少", "获取", "查看", "显示", "列出",
                          "query", "find", "search", "get", "show", "list", "what", "how"]
        # 存储关键词
        store_keywords = ["存储", "保存", "记录", "添加", "新增",
                          "store", "save", "add", "export"]
        # 删除关键词
        delete_keywords = ["删除", "移除", "delete", "remove"]
        # 密码生成
        password_keywords = ["生成密码", "随机密码", "generate password", "gen password"]

        if any(kw in text for kw in password_keywords):
            length = 16
            import re
            match = re.search(r"(\d+)\s*位", text)
            if match:
                length = int(match.group(1))
            return ParsedIntent(
                action=ActionType.GENERATE_PASSWORD,
                data={"length": length},
                confidence=0.8,
                reply="正在为您生成随机密码...",
            )

        if any(kw in text for kw in delete_keywords):
            return ParsedIntent(
                action=ActionType.DELETE,
                search_query=user_input,
                confidence=0.6,
                reply="正在查找要删除的条目...",
            )

        if any(kw in text for kw in store_keywords):
            # 尝试提取 export 行
            import re
            export_lines = re.findall(r"export\s+\w+=\S+", text)
            has_credential = any(kw in text for kw in ["密码", "账号", "password", "username", "登录"])

            entry_type = "credential" if has_credential else "env_var" if export_lines else "note"
            data = {}
            if export_lines:
                data["lines"] = export_lines
            elif has_credential:
                # 尝试提取用户名密码
                user_match = re.search(r"(?:用户名|username|账号)[：:\s]*(\S+)", text)
                pass_match = re.search(r"(?:密码|password)[：:\s]*(\S+)", text)
                if user_match:
                    data["username"] = user_match.group(1)
                if pass_match:
                    data["password"] = pass_match.group(1)

            return ParsedIntent(
                action=ActionType.STORE,
                entry_type=entry_type,
                data=data if data else None,
                confidence=0.6,
                reply="正在为您存储...",
            )

        if any(kw in text for kw in query_keywords):
            return ParsedIntent(
                action=ActionType.QUERY,
                search_query=user_input,
                confidence=0.6,
                reply="正在为您查询...",
            )

        return ParsedIntent(
            action=ActionType.CHITCHAT,
            confidence=0.3,
            reply="抱歉，我没有理解您的意思。您可以尝试:\n"
                  "- 存储: \"保存 xx 项目的环境变量: export A=1\"\n"
                  "- 查询: \"查询 xx 项目的账号密码\"\n"
                  "- 列表: \"列出所有项目\"\n"
                  "- 帮助: 输入 /help",
        )

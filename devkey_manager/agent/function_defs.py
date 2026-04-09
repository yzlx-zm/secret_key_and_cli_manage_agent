"""LLM 函数调用 Schema 定义"""

# 用于 function calling 的工具定义（当 LLM 支持时可用）
INTENT_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "parse_intent",
        "description": "解析用户的密钥管理请求为结构化意图",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "store", "query", "update", "delete",
                        "list", "generate_password",
                        "import_data", "export_data",
                        "backup", "help", "chitchat",
                    ],
                    "description": "用户意图的动作类型",
                },
                "entry_type": {
                    "type": "string",
                    "enum": [
                        "env_var", "credential", "api_key",
                        "ssh_key", "connection", "note",
                    ],
                    "description": "条目类型",
                },
                "project": {
                    "type": "string",
                    "description": "项目名称",
                },
                "title": {
                    "type": "string",
                    "description": "条目标题",
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "标签列表",
                },
                "data": {
                    "type": "object",
                    "description": "条目的数据内容",
                },
                "search_query": {
                    "type": "string",
                    "description": "搜索关键词（用于 query/update/delete）",
                },
                "confidence": {
                    "type": "number",
                    "description": "意图判断的信心程度 (0.0-1.0)",
                },
                "reply": {
                    "type": "string",
                    "description": "自然语言回复",
                },
            },
            "required": ["action", "confidence", "reply"],
        },
    },
}

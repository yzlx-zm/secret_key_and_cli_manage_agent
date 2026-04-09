"""全文搜索引擎 - 跨条目搜索与排名"""


class SearchEngine:
    """基于 token 匹配的全文搜索。"""

    @staticmethod
    def search(
        entries: list,
        query: str,
        project: str | None = None,
        entry_type: str | None = None,
        limit: int = 20,
    ) -> list[tuple]:
        """
        搜索条目并按相关性排名。

        Returns:
            [(entry, score), ...] 按分数降序排列
        """
        query_tokens = SearchEngine._tokenize(query)
        if not query_tokens:
            return []

        results = []
        for entry in entries:
            if entry.is_deleted:
                continue
            if project and entry.project != project:
                continue
            if entry_type and entry.entry_type.value != entry_type:
                continue

            score = SearchEngine._score(entry, query_tokens)
            if score > 0:
                results.append((entry, score))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """分词：小写化，按空白和标点拆分。"""
        text = text.lower()
        # 简单分词：空白和常见标点
        separators = " \t\n,;:!?|/\\()[]{}\"'"
        for sep in separators:
            text = text.replace(sep, " ")
        return [t for t in text.split() if t]

    @staticmethod
    def _score(entry, query_tokens: list[str]) -> float:
        """计算条目与查询的相关性分数。"""
        text = entry.build_search_text()
        score = 0.0

        for token in query_tokens:
            # 标题匹配权重最高
            if token in entry.title.lower():
                score += 3.0
            # 项目名匹配
            if entry.project and token in entry.project.lower():
                score += 2.5
            # 标签匹配
            for tag in entry.tags:
                if token in tag.lower():
                    score += 2.0
            # 描述匹配
            if entry.description and token in entry.description.lower():
                score += 1.5
            # 数据字段匹配
            if token in text:
                score += 1.0

        return score

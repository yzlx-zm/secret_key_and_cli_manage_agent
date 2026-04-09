"""加密数据仓库 - CRUD 操作"""

from datetime import datetime
from typing import Optional

from ..crypto.encryptor import VaultEncryptor
from ..crypto.session import SessionManager
from ..store.models import VaultEntry, EntryType, VaultFile
from ..utils.logger import setup_logger

logger = setup_logger("devkey.repository")


class VaultRepository:
    """加密仓库的 CRUD 操作。"""

    def __init__(
        self,
        encryptor: VaultEncryptor,
        session: SessionManager,
    ):
        self.encryptor = encryptor
        self.session = session
        self._cache: Optional[VaultFile] = None

    def _load(self) -> VaultFile:
        """从加密文件加载数据（使用会话密钥）。"""
        if self._cache is not None:
            return self._cache

        key = self.session.fernet_key
        if key is None:
            raise PermissionError("会话未解锁，请先输入主密码")

        if not self.encryptor.is_vault_exists():
            self._cache = VaultFile()
            return self._cache

        raw = self.encryptor.decrypt_with_key(key)
        self._cache = VaultFile(**raw)
        return self._cache

    def _save(self, vault: VaultFile) -> None:
        """加密并保存到文件。"""
        key = self.session.fernet_key
        if key is None:
            raise PermissionError("会话未解锁")

        self.encryptor.encrypt_with_key(vault.model_dump(mode="json"), key)
        self._cache = vault
        self.session.refresh_timeout()

    def _save_as_new(self, master_password: str, vault: VaultFile) -> None:
        """首次创建时使用主密码加密（无会话密钥）。"""
        self.encryptor.encrypt(vault.model_dump(mode="json"), master_password)
        self._cache = vault

    def add(self, entry: VaultEntry) -> str:
        """添加条目，返回条目 ID。"""
        vault = self._load()
        vault.entries.append(entry)
        self._update_metadata(vault)
        self._save(vault)
        logger.info(f"添加条目: {entry.title} ({entry.id})")
        return entry.id

    def get(self, entry_id: str) -> Optional[VaultEntry]:
        """按 ID 获取条目。"""
        vault = self._load()
        for entry in vault.entries:
            if entry.id == entry_id and not entry.is_deleted:
                return entry
        return None

    def update(self, entry_id: str, updates: dict) -> Optional[VaultEntry]:
        """部分更新条目字段。"""
        vault = self._load()
        for i, entry in enumerate(vault.entries):
            if entry.id == entry_id and not entry.is_deleted:
                update_data = updates.copy()
                update_data["updated_at"] = datetime.now()
                update_data["version"] = entry.version + 1
                vault.entries[i] = entry.model_copy(update=update_data)
                self._update_metadata(vault)
                self._save(vault)
                logger.info(f"更新条目: {entry_id}")
                return vault.entries[i]
        return None

    def delete(self, entry_id: str) -> bool:
        """软删除条目。"""
        vault = self._load()
        for i, entry in enumerate(vault.entries):
            if entry.id == entry_id and not entry.is_deleted:
                vault.entries[i] = entry.model_copy(
                    update={"is_deleted": True, "updated_at": datetime.now()}
                )
                self._update_metadata(vault)
                self._save(vault)
                logger.info(f"删除条目: {entry_id}")
                return True
        return False

    def search(
        self,
        query: Optional[str] = None,
        project: Optional[str] = None,
        entry_type: Optional[EntryType] = None,
        tags: Optional[list[str]] = None,
    ) -> list[VaultEntry]:
        """多条件搜索。"""
        vault = self._load()
        results = []
        query_lower = query.lower() if query else None

        for entry in vault.entries:
            if entry.is_deleted:
                continue
            if project and entry.project != project:
                continue
            if entry_type and entry.entry_type != entry_type:
                continue
            if tags and not all(t in entry.tags for t in tags):
                continue
            if query_lower:
                search_text = entry.build_search_text()
                if query_lower not in search_text:
                    # 尝试分词匹配
                    tokens = query_lower.split()
                    if not any(t in search_text for t in tokens):
                        continue
            results.append(entry)

        return results

    def list_projects(self) -> list[str]:
        """列出所有项目名称。"""
        vault = self._load()
        projects = set()
        for entry in vault.entries:
            if entry.project and not entry.is_deleted:
                projects.add(entry.project)
        return sorted(projects)

    def list_all(self, include_deleted: bool = False) -> list[VaultEntry]:
        """列出所有条目。"""
        vault = self._load()
        if include_deleted:
            return vault.entries
        return [e for e in vault.entries if not e.is_deleted]

    def clear_cache(self) -> None:
        """清除内存缓存。"""
        self._cache = None

    @staticmethod
    def _update_metadata(vault: VaultFile) -> None:
        """更新仓库元数据。"""
        active = [e for e in vault.entries if not e.is_deleted]
        vault.metadata["total_entries"] = len(active)
        vault.metadata["projects"] = sorted(
            {e.project for e in active if e.project}
        )

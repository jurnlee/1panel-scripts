"""Hub 同步器"""

import logging
from pathlib import Path
from typing import Optional

from .config import SyncConfig, SYNC_CONFIGS, DB_BASE_PATH
from .db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class HubSyncer:
    """Hub 同步器"""

    def __init__(self, repo_path: Path, configs: Optional[list[SyncConfig]] = None):
        self.repo_path = repo_path
        self.configs = configs or [SyncConfig.from_dict(c) for c in SYNC_CONFIGS]

    def sync(self) -> dict[str, int]:
        """执行同步"""
        results = {}

        # 按数据库分组，减少连接次数
        db_groups: dict[str, list[SyncConfig]] = {}
        for config in self.configs:
            db_key = str(config.db_path)
            if db_key not in db_groups:
                db_groups[db_key] = []
            db_groups[db_key].append(config)

        # 逐个数据库处理
        for db_path_str, configs in db_groups.items():
            db_path = Path(db_path_str)
            if not db_path.exists():
                logger.warning(f"数据库不存在: {db_path}")
                for config in configs:
                    results[config.source_dir] = 0
                continue

            with DatabaseManager(db_path) as db:
                for config in configs:
                    count = self._sync_config(db, config)
                    results[config.source_dir] = count

                db.commit()

        return results

    def _sync_config(self, db: DatabaseManager, config: SyncConfig) -> int:
        """同步单个配置"""
        source_dir = self.repo_path / config.source_dir

        if not source_dir.exists():
            logger.warning(f"目录不存在: {source_dir}")
            return 0

        count = 0
        # 支持多类型文件匹配
        for pattern in config.get_file_patterns():
            for file_path in source_dir.glob(pattern):
                try:
                    content = file_path.read_text(encoding="utf-8")
                    name = file_path.stem  # 文件名（不含扩展名）

                    if db.upsert_record(config, name, content):
                        count += 1
                        logger.info(f"同步成功: {config.source_dir}/{file_path.name}")
                except Exception as e:
                    logger.error(f"处理文件失败 [{file_path}]: {e}")

        return count

    def dry_run(self) -> dict[str, list[str]]:
        """预览模式"""
        results = {}

        for config in self.configs:
            source_dir = self.repo_path / config.source_dir
            files = []

            if source_dir.exists():
                for pattern in config.get_file_patterns():
                    for f in source_dir.glob(pattern):
                        files.append(f.stem)

            results[config.source_dir] = files

        return results

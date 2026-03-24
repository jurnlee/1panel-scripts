"""数据库管理器"""

import logging
import sqlite3
from pathlib import Path
from typing import Optional

from .config import SyncConfig

logger = logging.getLogger(__name__)


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def connect(self):
        """连接数据库"""
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        logger.debug(f"已连接数据库: {self.db_path}")

    def close(self):
        """关闭连接"""
        if self.conn:
            self.conn.close()
            self.conn = None

    def upsert_record(self, config: SyncConfig, name: str, content: str) -> bool:
        """插入或更新记录"""
        name_col = config.columns["name"]
        content_col = config.columns["content"]
        table = config.table

        try:
            cursor = self.conn.cursor()
            # 检查是否存在
            cursor.execute(f"SELECT id FROM {table} WHERE {name_col} = ?", (name,))
            row = cursor.fetchone()

            if row:
                # 更新
                cursor.execute(
                    f"UPDATE {table} SET {content_col} = ? WHERE {name_col} = ?",
                    (content, name),
                )
                logger.debug(f"更新记录: {table}.{name}")
            else:
                # 插入
                cursor.execute(
                    f"INSERT INTO {table} ({name_col}, {content_col}) VALUES (?, ?)",
                    (name, content),
                )
                logger.debug(f"插入记录: {table}.{name}")

            return True
        except sqlite3.Error as e:
            logger.error(f"数据库操作失败 [{table}.{name}]: {e}")
            return False

    def commit(self):
        """提交事务"""
        if self.conn:
            self.conn.commit()

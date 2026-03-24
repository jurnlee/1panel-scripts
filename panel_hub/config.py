"""配置模块"""

import json
import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Union

logger = logging.getLogger(__name__)

# ============== Git 仓库配置 ==============

GIT_REPO_URL = "https://github.com/your-repo/1panel-hub.git"  # 替换为实际仓库地址
GIT_BRANCH = "main"

# ============== 数据库基础路径 ==============

DB_BASE_PATH = Path("/opt/1panel/db")

# ============== 目录同步配置 ==============
# 扩展点：添加新目录只需在此配置
# source_dir: Git 仓库中的目录名
# db_file: 数据库文件名
# table: 目标数据库表名
# columns: 列名映射 {文件属性: 数据库列名}
# file_pattern: 文件匹配模式（字符串或列表，支持多类型）

SYNC_CONFIGS = [
    {
        "source_dir": "compose-templates",
        "db_file": "agent.db",
        "table": "compose_templates",
        "columns": {"name": "name", "content": "content"},
        "file_pattern": ["*.yaml", "*.yml"],  # 支持多类型
    },
    {
        "source_dir": "script-libraries",
        "db_file": "core.db",
        "table": "script_libraries",
        "columns": {"name": "name", "content": "script"},
        "file_pattern": "*.sh",  # 单类型也可以用字符串
    },
    # 未来扩展示例：
    # {
    #     "source_dir": "app-templates",
    #     "db_file": "core.db",
    #     "table": "app_templates",
    #     "columns": {"name": "name", "content": "template"},
    #     "file_pattern": ["*.json", "*.json5"],
    # },
]


@dataclass
class SyncConfig:
    """同步配置"""
    source_dir: str
    db_file: str
    table: str
    columns: dict
    file_pattern: Union[str, list[str]]  # 支持字符串或列表
    db_base_path: Optional[Path] = None

    def get_file_patterns(self) -> list[str]:
        """获取文件匹配模式列表"""
        if isinstance(self.file_pattern, str):
            return [self.file_pattern]
        return self.file_pattern

    def get_db_path(self, base_path: Optional[Path] = None) -> Path:
        """数据库完整路径"""
        base = base_path or self.db_base_path or DB_BASE_PATH
        return base / self.db_file

    @property
    def db_path(self) -> Path:
        """数据库完整路径（向后兼容）"""
        return self.get_db_path()

    @classmethod
    def from_dict(cls, data: dict, db_base_path: Optional[Path] = None) -> "SyncConfig":
        """从字典创建配置"""
        return cls(
            source_dir=data["source_dir"],
            db_file=data["db_file"],
            table=data["table"],
            columns=data["columns"],
            file_pattern=data["file_pattern"],
            db_base_path=db_base_path,
        )


@dataclass
class AppConfig:
    """应用配置"""
    git_repo_url: str
    git_branch: str
    db_base_path: Path
    sync_configs: list[SyncConfig]
    repo_path: Optional[Path] = None  # 本地仓库路径（指定则跳过 git 操作）

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        """从字典创建配置"""
        db_base_path = Path(data.get("db_base_path", str(DB_BASE_PATH)))
        sync_configs = [
            SyncConfig.from_dict(c, db_base_path)
            for c in data.get("sync_configs", SYNC_CONFIGS)
        ]
        repo_path = Path(data["repo_path"]) if data.get("repo_path") else None
        return cls(
            git_repo_url=data.get("git_repo_url", GIT_REPO_URL),
            git_branch=data.get("git_branch", GIT_BRANCH),
            db_base_path=db_base_path,
            sync_configs=sync_configs,
            repo_path=repo_path,
        )

    @classmethod
    def load_from_file(cls, config_path: Path) -> "AppConfig":
        """从配置文件加载 (JSON 格式)"""
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        content = config_path.read_text(encoding="utf-8")
        data = json.loads(content)

        logger.info(f"已加载配置文件: {config_path}")
        return cls.from_dict(data)


def get_default_config() -> AppConfig:
    """获取默认配置"""
    return AppConfig(
        git_repo_url=GIT_REPO_URL,
        git_branch=GIT_BRANCH,
        db_base_path=DB_BASE_PATH,
        sync_configs=[SyncConfig.from_dict(c) for c in SYNC_CONFIGS],
        repo_path=None,
    )

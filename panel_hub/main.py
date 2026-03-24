#!/usr/bin/env python3
"""1Panel Hub 同步工具 - 入口"""

import argparse
import logging
import sys
from pathlib import Path

from .config import (
    AppConfig,
    SyncConfig,
    get_default_config,
    DB_BASE_PATH,
    GIT_REPO_URL,
    GIT_BRANCH,
)
from .git_syncer import GitSyncer
from .hub_syncer import HubSyncer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="1Panel Hub 同步工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                              # 使用默认配置同步
  %(prog)s --config sync.json           # 使用配置文件
  %(prog)s --db-base /opt/1panel/db     # 指定数据库基础路径
  %(prog)s --repo ./1panel-hub          # 使用本地仓库（跳过 git 操作）
  %(prog)s --dry-run                    # 预览模式，不写入数据库

配置文件格式 (JSON):
  {
    "git_repo_url": "https://github.com/xxx/1panel-hub.git",
    "git_branch": "main",
    "db_base_path": "/opt/1panel/db",
    "repo_path": "/path/to/local/repo",
    "sync_configs": [
      {"source_dir": "compose-templates", "db_file": "agent.db",
       "table": "compose_templates", "columns": {"name": "name", "content": "content"},
       "file_pattern": ["*.yaml", "*.yml"]}
    ]
  }
        """,
    )
    parser.add_argument(
        "-c", "--config",
        type=Path,
        default=None,
        help="配置文件路径 (JSON 格式)",
    )
    parser.add_argument(
        "--db-base",
        type=Path,
        default=None,
        help=f"数据库基础路径 (默认: {DB_BASE_PATH})",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="本地仓库路径（指定则跳过 git 同步）",
    )
    parser.add_argument(
        "--repo-url",
        type=str,
        default=None,
        help=f"Git 仓库地址 (默认: {GIT_REPO_URL})",
    )
    parser.add_argument(
        "--branch",
        type=str,
        default=None,
        help=f"Git 分支 (默认: {GIT_BRANCH})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="预览模式，仅打印将执行的操作",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="显示详细日志",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 加载配置（优先级：命令行 > 配置文件 > 默认值）
    if args.config:
        try:
            app_config = AppConfig.load_from_file(args.config)
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            sys.exit(1)
    else:
        # 尝试加载默认配置文件，不存在则使用硬编码默认值
        default_config_path = Path('./sync-config.json')
        if default_config_path.exists():
            app_config = AppConfig.load_from_file(default_config_path)
        else:
            logger.info("未找到配置文件，使用默认配置")
            app_config = get_default_config()

    # 命令行参数覆盖配置文件
    if args.db_base:
        app_config.db_base_path = args.db_base
        # 更新所有 sync_config 的 db_base_path
        for cfg in app_config.sync_configs:
            cfg.db_base_path = args.db_base

    repo_url = args.repo_url or app_config.git_repo_url
    branch = args.branch or app_config.git_branch

    # 确定仓库路径（命令行参数 > 配置文件 > 默认）
    if args.repo:
        repo_path = args.repo
        skip_git = True
    elif app_config.repo_path:
        repo_path = app_config.repo_path
        skip_git = True
    else:
        repo_path = Path("/tmp/1panel-hub")
        skip_git = False

    # Git 同步
    if not skip_git:
        syncer = GitSyncer(repo_url, repo_path, branch)
        if not syncer.sync():
            logger.error("Git 同步失败，退出")
            sys.exit(1)

    # 数据库同步
    hub_syncer = HubSyncer(repo_path, app_config.sync_configs)

    if args.dry_run:
        logger.info("[DRY-RUN] 预览模式，以下是将同步的内容：")
        results = hub_syncer.dry_run()
        for dir_name, files in results.items():
            config = next((c for c in app_config.sync_configs if c.source_dir == dir_name), None)
            if config:
                logger.info(f"  {config.db_file} -> {config.table}:")
                for f in files:
                    logger.info(f"    - {f}")
    else:
        results = hub_syncer.sync()

        logger.info("=" * 40)
        logger.info("同步完成:")
        for dir_name, count in results.items():
            logger.info(f"  {dir_name}: {count} 条记录")


if __name__ == "__main__":
    main()

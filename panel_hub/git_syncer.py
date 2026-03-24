"""Git 仓库同步器"""

import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


class GitSyncer:
    """Git 仓库同步器"""

    def __init__(self, repo_url: str, local_path: Path, branch: str = "main"):
        self.repo_url = repo_url
        self.local_path = local_path
        self.branch = branch

    def sync(self) -> bool:
        """同步仓库（克隆或拉取）"""
        try:
            if self.local_path.exists():
                return self._pull()
            else:
                return self._clone()
        except subprocess.CalledProcessError as e:
            logger.error(f"Git 操作失败: {e}")
            return False

    def _clone(self) -> bool:
        """克隆仓库"""
        logger.info(f"克隆仓库: {self.repo_url}")
        result = subprocess.run(
            ["git", "clone", "-b", self.branch, self.repo_url, str(self.local_path)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            logger.error(f"克隆失败: {result.stderr}")
            return False
        logger.info("克隆成功")
        return True

    def _pull(self) -> bool:
        """拉取更新"""
        logger.info(f"拉取更新: {self.local_path}")
        result = subprocess.run(
            ["git", "-C", str(self.local_path), "fetch", "--all"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            logger.error(f"Fetch 失败: {result.stderr}")
            return False

        result = subprocess.run(
            ["git", "-C", str(self.local_path), "reset", "--hard", f"origin/{self.branch}"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            logger.error(f"Reset 失败: {result.stderr}")
            return False

        logger.info("拉取成功")
        return True

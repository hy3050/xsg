"""
Git Tools — GitHub API integration for branch management and PR creation.
"""

import logging
from typing import List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class GitTools:
    """Handles all git operations: file reads, branch creation, and PR submission."""

    def __init__(self, repo_path: str, token: str, owner: Optional[str] = None, repo: Optional[str] = None):
        self.repo_path = Path(repo_path)
        self.token = token
        self._owner = owner
        self._repo = repo

    async def get_changed_files(self, base_branch: str = "main") -> List[str]:
        """Get list of files changed relative to base branch."""
        import subprocess
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", f"origin/{base_branch}...HEAD"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
            )
            return [f.strip() for f in result.stdout.splitlines() if f.strip()]
        except Exception as e:
            logger.warning(f"Failed to get changed files: {e}")
            return []

    async def create_branch(self, branch_name: str, base_branch: str = "main") -> bool:
        """Create a new branch for a fix."""
        import subprocess
        try:
            subprocess.run(["git", "checkout", "-b", branch_name], cwd=self.repo_path, check=True)
            return True
        except Exception as e:
            logger.error(f"Failed to create branch {branch_name}: {e}")
            return False

    async def commit_and_push(self, files: List[str], message: str, branch: str) -> bool:
        """Commit changes and push to remote."""
        import subprocess
        try:
            for f in files:
                subprocess.run(["git", "add", f], cwd=self.repo_path, check=True)
            subprocess.run(["git", "commit", "-m", message], cwd=self.repo_path, check=True)
            subprocess.run(["git", "push", "origin", branch], cwd=self.repo_path, check=True)
            return True
        except Exception as e:
            logger.error(f"Failed to commit/push: {e}")
            return False

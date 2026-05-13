"""
PR Agent — Creates GitHub Pull Requests for validated patches.
"""

import logging
from typing import Optional

from ..models.debt_issue import CodePatch
from ..tools.git_tools import GitTools
from ..tools.llm_client import LLMClient

logger = logging.getLogger(__name__)


class PRAgent:
    """Submits validated code patches as GitHub Pull Requests."""

    def __init__(self, git: GitTools, llm: LLMClient):
        self.git = git
        self.llm = llm
        self.last_token_usage = 0

    async def submit_pr(
        self,
        patch: CodePatch,
        base_branch: str = "main",
    ) -> Optional[str]:
        """Create a branch, commit the patch, and open a PR. Returns PR URL."""
        try:
            # Create feature branch
            created = await self.git.create_branch(patch.branch_name, base_branch)
            if not created:
                return None

            # Write patched file
            with open(patch.file_path, "r", encoding="utf-8") as f:
                content = f.read()
            patched = content.replace(patch.original_code, patch.patched_code)
            with open(patch.file_path, "w", encoding="utf-8") as f:
                f.write(patched)

            # Commit and push
            pushed = await self.git.commit_and_push(
                files=[patch.file_path],
                message=f"{patch.pr_title}\n\n{patch.patch_description}",
                branch=patch.branch_name,
            )
            if not pushed:
                return None

            # Open PR via GitHub API
            pr_url = await self._create_github_pr(patch, base_branch)
            return pr_url

        except Exception as e:
            logger.error(f"PR submission failed: {e}")
            return None

    async def _create_github_pr(self, patch: CodePatch, base_branch: str) -> Optional[str]:
        """Call GitHub API to create the pull request."""
        import httpx
        import re

        # Extract owner/repo from remote URL
        owner, repo = await self.git._get_repo_info()
        if not owner or not repo:
            logger.warning("Could not determine GitHub owner/repo")
            return None

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"https://api.github.com/repos/{owner}/{repo}/pulls",
                headers={
                    "Authorization": f"token {self.git.token}",
                    "Accept": "application/vnd.github.v3+json",
                },
                json={
                    "title": patch.pr_title,
                    "body": patch.pr_body,
                    "head": patch.branch_name,
                    "base": base_branch,
                },
            )
            if resp.status_code == 201:
                return resp.json().get("html_url")
            else:
                logger.error(f"GitHub PR creation failed: {resp.status_code} {resp.text}")
                return None

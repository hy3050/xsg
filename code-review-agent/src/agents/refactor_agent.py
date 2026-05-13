"""
Refactor Agent — Generates code patches to fix identified technical debt.
"""

import logging
from typing import Optional

from ..models.debt_issue import DebtIssue, CodePatch
from ..tools.llm_client import LLMClient

logger = logging.getLogger(__name__)

REFACTOR_SYSTEM = """You are an expert software engineer. Given a code snippet with a technical debt issue,
generate a clean refactored version that:
1. Fixes the specific issue described
2. Maintains the exact same external behavior
3. Follows modern best practices for the language
4. Adds appropriate documentation if missing
5. Is minimal in scope — change only what's needed

Return JSON: {
  "patched_code": "...",
  "explanation": "...",
  "pr_title": "...",
  "pr_body": "..."
}"""


class RefactorAgent:
    """Generates code patches using LLM with architecture-aware prompting."""

    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_token_usage = 0

    async def generate_patch(self, issue: DebtIssue) -> Optional[CodePatch]:
        """Generate a code patch for a given debt issue."""
        try:
            original_code = self._read_code_section(issue)

            prompt = f"""File: {issue.file_path}
Lines {issue.line_start}-{issue.line_end}

Issue ({issue.severity}/{issue.category.value}): {issue.description}
Suggestion: {issue.suggestion}

Original code:
```
{original_code}
```

Generate a clean fix for this issue."""

            response = await self.llm.complete(
                system=REFACTOR_SYSTEM,
                user=prompt,
                max_tokens=3000,
                response_format="json",
            )
            self.last_token_usage = response.tokens_used

            import json
            data = json.loads(response.content)

            branch_name = f"codeguard/fix-{issue.issue_id}-{issue.category.value}"

            return CodePatch(
                issue=issue,
                file_path=issue.file_path,
                original_code=original_code,
                patched_code=data["patched_code"],
                patch_description=data["explanation"],
                branch_name=branch_name,
                pr_title=data.get("pr_title", f"fix: resolve {issue.category.value} issue in {issue.file_path}"),
                pr_body=data.get("pr_body", f"Auto-generated fix for: {issue.description}"),
            )
        except Exception as e:
            logger.error(f"Failed to generate patch for issue {issue.issue_id}: {e}")
            return None

    def _read_code_section(self, issue: DebtIssue) -> str:
        """Read the relevant code section from the file."""
        try:
            with open(issue.file_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            start = max(0, issue.line_start - 1)
            end = min(len(lines), issue.line_end + 5)
            return "".join(lines[start:end])
        except Exception:
            return issue.code_snippet

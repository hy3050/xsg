"""
Planner Agent — Uses chain-of-thought reasoning to prioritize technical debt issues.
"""

import json
import logging
from typing import List, Dict, Any

from ..models.debt_issue import DebtIssue, Severity
from ..tools.llm_client import LLMClient

logger = logging.getLogger(__name__)

PLANNER_SYSTEM = """You are a senior software architect. Given a list of technical debt issues, 
use chain-of-thought reasoning to:
1. Assess the business impact of each issue
2. Estimate the refactoring effort and risk
3. Identify dependencies between issues (fixing A may resolve B)
4. Output a prioritized list with reasoning

Think step by step before giving your final ranking.
Return JSON: {"reasoning": "...", "prioritized_ids": ["id1", "id2", ...]}"""


class PlannerAgent:
    """Prioritizes detected issues using multi-step LLM reasoning."""

    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_token_usage = 0

    async def prioritize(
        self,
        issues: List[DebtIssue],
        context: Dict[str, Any],
    ) -> List[DebtIssue]:
        """Return issues sorted by priority using CoT reasoning."""
        if not issues:
            return []

        # Build issue summary for LLM
        issues_summary = json.dumps(
            [i.to_dict() for i in issues[:50]],  # Cap at 50 to manage tokens
            indent=2,
        )

        prompt = f"""Codebase context:
{json.dumps(context, indent=2)}

Issues to prioritize:
{issues_summary}

Prioritize these issues. Consider: severity, security risk, business impact, fix complexity."""

        try:
            response = await self.llm.complete(
                system=PLANNER_SYSTEM,
                user=prompt,
                max_tokens=3000,
                response_format="json",
            )
            self.last_token_usage = response.tokens_used
            data = json.loads(response.content)
            
            logger.info(f"Planner reasoning: {data.get('reasoning', '')[:200]}...")
            
            # Reorder by LLM priority
            priority_order = {id_: i for i, id_ in enumerate(data.get("prioritized_ids", []))}
            sorted_issues = sorted(
                issues,
                key=lambda x: priority_order.get(x.issue_id, 999)
            )
            return sorted_issues
        except Exception as e:
            logger.warning(f"Planner LLM failed, falling back to severity sort: {e}")
            return sorted(issues, key=lambda x: x.severity.value, reverse=True)

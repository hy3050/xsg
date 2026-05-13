"""
Tests for the Planner Agent.
"""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock

from src.agents.planner_agent import PlannerAgent
from src.models.debt_issue import DebtIssue, DebtCategory, Severity
from src.tools.llm_client import LLMClient, LLMResponse


def make_issue(issue_id: str, severity: Severity, category: str = "security") -> DebtIssue:
    issue = DebtIssue(
        file_path="test.py",
        line_start=1,
        line_end=10,
        category=DebtCategory(category),
        severity=severity,
        description=f"Issue {issue_id}",
        suggestion="Fix it",
    )
    issue.issue_id = issue_id
    return issue


@pytest.fixture
def planner():
    llm = MagicMock(spec=LLMClient)
    return PlannerAgent(llm=llm)


class TestPlannerAgent:
    @pytest.mark.asyncio
    async def test_prioritizes_by_llm_order(self, planner):
        issues = [
            make_issue("aaa", Severity.LOW),
            make_issue("bbb", Severity.CRITICAL),
            make_issue("ccc", Severity.MEDIUM),
        ]
        # LLM says: ccc first, then bbb, then aaa
        planner.llm.complete = AsyncMock(return_value=LLMResponse(
            content=json.dumps({"reasoning": "ccc is most impactful", "prioritized_ids": ["ccc", "bbb", "aaa"]}),
            tokens_used=200,
            model="gpt-4o",
        ))
        result = await planner.prioritize(issues, context={})
        assert result[0].issue_id == "ccc"
        assert result[1].issue_id == "bbb"

    @pytest.mark.asyncio
    async def test_fallback_to_severity_on_llm_failure(self, planner):
        issues = [
            make_issue("x1", Severity.LOW),
            make_issue("x2", Severity.CRITICAL),
            make_issue("x3", Severity.HIGH),
        ]
        planner.llm.complete = AsyncMock(side_effect=Exception("LLM unreachable"))
        result = await planner.prioritize(issues, context={})
        # Falls back to severity sort: CRITICAL first
        assert result[0].severity == Severity.CRITICAL

    @pytest.mark.asyncio
    async def test_empty_issues_returns_empty(self, planner):
        result = await planner.prioritize([], context={})
        assert result == []

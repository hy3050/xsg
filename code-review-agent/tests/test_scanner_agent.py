"""
Tests for the Scanner Agent.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

from src.models.debt_issue import DebtIssue, DebtCategory, Severity, ScanResult
from src.agents.scanner_agent import ScannerAgent, ScannerConfig
from src.tools.llm_client import LLMClient, LLMResponse


@pytest.fixture
def mock_llm():
    llm = MagicMock(spec=LLMClient)
    llm.complete = AsyncMock(return_value=LLMResponse(
        content='[]',
        tokens_used=100,
        model="gpt-4o",
    ))
    return llm


@pytest.fixture
def scanner(mock_llm, tmp_path):
    return ScannerAgent(llm=mock_llm, repo_path=str(tmp_path))


class TestRuleBasedScan:
    def test_detects_hardcoded_password(self, scanner, tmp_path):
        code = '''
def connect():
    password = "supersecret123"
    db.connect(password=password)
'''
        target = tmp_path / "db.py"
        target.write_text(code)
        issues = scanner._rule_based_scan(code, target)
        assert any(i.category.value == "security" for i in issues)
        assert any(i.severity == Severity.CRITICAL for i in issues)

    def test_no_false_positive_on_example(self, scanner, tmp_path):
        code = '# example: password = "changeme"'
        target = tmp_path / "docs.py"
        target.write_text(code)
        issues = scanner._rule_based_scan(code, target)
        security_issues = [i for i in issues if i.category.value == "security"]
        assert len(security_issues) == 0

    def test_detects_missing_docstring(self, scanner, tmp_path):
        code = '''
def complex_function(a, b, c, d, e, f):
    if a:
        if b:
            for x in c:
                while d:
                    if e:
                        return f
    return None
'''
        target = tmp_path / "logic.py"
        target.write_text(code)
        issues = scanner._rule_based_scan(code, target)
        doc_issues = [i for i in issues if i.category.value == "documentation"]
        assert len(doc_issues) >= 1

    def test_detects_high_complexity(self, scanner, tmp_path):
        branches = "\n    ".join(["if True: pass"] * 25)
        code = f"def mega_function():\n    {branches}\n"
        target = tmp_path / "complex.py"
        target.write_text(code)
        issues = scanner._rule_based_scan(code, target)
        complexity_issues = [i for i in issues if i.category.value == "complexity"]
        assert len(complexity_issues) >= 1
        assert complexity_issues[0].severity == Severity.HIGH


class TestScannerIntegration:
    @pytest.mark.asyncio
    async def test_scan_returns_scan_result(self, scanner, tmp_path, mock_llm):
        # Create a sample file with issues
        sample = tmp_path / "app.py"
        sample.write_text('api_key = "sk-hardcoded-key-12345"\n')

        result = await scanner.scan(severity_threshold="low")
        assert isinstance(result, ScanResult)
        assert result.files_scanned >= 1

    @pytest.mark.asyncio
    async def test_scan_filters_by_severity(self, scanner, tmp_path, mock_llm):
        sample = tmp_path / "low_issue.py"
        sample.write_text('''
def undocumented(a, b, c, d, e, f):
    # No docstring, but low severity
    return a + b + c + d + e + f
''')
        result_high = await scanner.scan(severity_threshold="high")
        result_low = await scanner.scan(severity_threshold="low")
        # Low threshold should find at least as many issues
        assert len(result_low.issues) >= len(result_high.issues)

    def test_deduplication(self, scanner):
        issue1 = DebtIssue(
            file_path="a.py", line_start=1, line_end=5,
            category=DebtCategory("security"), severity=Severity.HIGH,
            description="test", suggestion="fix"
        )
        issue2 = DebtIssue(
            file_path="a.py", line_start=1, line_end=5,
            category=DebtCategory("security"), severity=Severity.HIGH,
            description="duplicate", suggestion="fix"
        )
        deduped = scanner._deduplicate([issue1, issue2])
        assert len(deduped) == 1

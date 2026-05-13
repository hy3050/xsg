"""
Scanner Agent — AST + LLM hybrid analysis for technical debt detection.
Supports Python, JavaScript/TypeScript, Java, and Go.
"""

import ast
import re
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path

from ..models.debt_issue import DebtIssue, ScanResult, Severity, DebtCategory
from ..tools.llm_client import LLMClient

logger = logging.getLogger(__name__)

SEVERITY_MAP = {
    "critical": Severity.CRITICAL,
    "high": Severity.HIGH,
    "medium": Severity.MEDIUM,
    "low": Severity.LOW,
}

SYSTEM_PROMPT = """You are an expert code reviewer specializing in technical debt detection.
Analyze the provided code and identify issues in these categories:
1. Security anti-patterns (SQL injection, hardcoded secrets, unsafe deserialization)
2. Deprecated API usage
3. Missing or inadequate documentation
4. High cyclomatic complexity (functions with too many branches)
5. Unused dependencies and dead code
6. Performance bottlenecks (N+1 queries, unnecessary loops)
7. Architecture violations (coupling, SOLID principle violations)

For each issue found, provide:
- category: one of [security, deprecated_api, documentation, complexity, dead_code, performance, architecture]
- severity: one of [critical, high, medium, low]
- line_start: starting line number
- line_end: ending line number  
- description: clear explanation of the problem
- suggestion: specific refactoring recommendation

Respond in valid JSON format as a list of issue objects."""


@dataclass
class ScannerConfig:
    max_file_size_kb: int = 500
    supported_extensions: tuple = (".py", ".js", ".ts", ".java", ".go")
    complexity_threshold: int = 10


class ScannerAgent:
    """
    Hybrid scanner combining AST static analysis with LLM semantic understanding.
    
    Pipeline:
    1. AST parse → extract structural metrics (complexity, imports, etc.)
    2. Rule-based pre-filter → flag obvious issues quickly
    3. LLM semantic analysis → deep reasoning on flagged sections
    4. Deduplication & ranking
    """

    def __init__(self, llm: LLMClient, repo_path: str, config: Optional[ScannerConfig] = None):
        self.llm = llm
        self.repo_path = Path(repo_path)
        self.config = config or ScannerConfig()
        self.last_token_usage = 0

    async def scan(
        self,
        files: Optional[List[str]] = None,
        severity_threshold: str = "medium",
    ) -> ScanResult:
        """
        Scan the codebase (or specific files) for technical debt.
        Returns a ScanResult with all discovered issues.
        """
        target_files = self._resolve_files(files)
        all_issues: List[DebtIssue] = []
        total_tokens = 0

        for file_path in target_files:
            try:
                issues, tokens = await self._scan_file(file_path)
                all_issues.extend(issues)
                total_tokens += tokens
            except Exception as e:
                logger.warning(f"Failed to scan {file_path}: {e}")

        # Filter by severity
        threshold_level = SEVERITY_MAP.get(severity_threshold, Severity.MEDIUM)
        filtered = [i for i in all_issues if i.severity.value >= threshold_level.value]

        self.last_token_usage = total_tokens
        return ScanResult(
            issues=filtered,
            files_scanned=len(target_files),
            tokens_used=total_tokens,
            codebase_summary=self._build_summary(target_files, all_issues),
        )

    def _resolve_files(self, files: Optional[List[str]]) -> List[Path]:
        """Resolve file list from explicit list or full repo walk."""
        if files:
            return [Path(f) for f in files if Path(f).suffix in self.config.supported_extensions]
        
        result = []
        for ext in self.config.supported_extensions:
            result.extend(self.repo_path.rglob(f"*{ext}"))
        
        # Filter out common non-source directories
        excluded = {"node_modules", ".git", "dist", "build", "__pycache__", ".venv", "venv"}
        return [
            f for f in result
            if not any(part in excluded for part in f.parts)
            and f.stat().st_size < self.config.max_file_size_kb * 1024
        ]

    async def _scan_file(self, file_path: Path) -> tuple[List[DebtIssue], int]:
        """Scan a single file using hybrid AST + LLM approach."""
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        issues = []
        tokens = 0

        # Fast rule-based checks first
        rule_issues = self._rule_based_scan(content, file_path)
        issues.extend(rule_issues)

        # LLM semantic analysis for complex issues
        llm_issues, llm_tokens = await self._llm_scan(content, file_path)
        issues.extend(llm_issues)
        tokens += llm_tokens

        return self._deduplicate(issues), tokens

    def _rule_based_scan(self, content: str, file_path: Path) -> List[DebtIssue]:
        """Fast regex + AST rule checks."""
        issues = []
        lines = content.splitlines()

        # Check for hardcoded secrets
        secret_patterns = [
            (r'(?i)(password|passwd|pwd|secret|token|api_key)\s*=\s*["\'][^"\']{8,}["\']', "Potential hardcoded secret"),
            (r'(?i)(aws_access_key|aws_secret)', "AWS credential pattern detected"),
        ]
        for pattern, description in secret_patterns:
            for i, line in enumerate(lines, 1):
                if re.search(pattern, line) and "example" not in line.lower():
                    issues.append(DebtIssue(
                        file_path=str(file_path),
                        line_start=i,
                        line_end=i,
                        category=DebtCategory.SECURITY,
                        severity=Severity.CRITICAL,
                        description=description,
                        suggestion="Move credentials to environment variables or a secrets manager.",
                        code_snippet=line.strip(),
                    ))

        # Python-specific AST analysis
        if file_path.suffix == ".py":
            issues.extend(self._python_ast_scan(content, file_path))

        return issues

    def _python_ast_scan(self, content: str, file_path: Path) -> List[DebtIssue]:
        """AST-based Python analysis for complexity and documentation."""
        issues = []
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return issues

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Check missing docstrings
                if not (node.body and isinstance(node.body[0], ast.Expr) and
                        isinstance(node.body[0].value, ast.Constant)):
                    if len(node.body) > 5:  # Only flag non-trivial functions
                        issues.append(DebtIssue(
                            file_path=str(file_path),
                            line_start=node.lineno,
                            line_end=node.end_lineno or node.lineno,
                            category=DebtCategory.DOCUMENTATION,
                            severity=Severity.LOW,
                            description=f"Function '{node.name}' lacks a docstring.",
                            suggestion=f"Add a docstring explaining what '{node.name}' does, its parameters, and return value.",
                            code_snippet=f"def {node.name}(...)",
                        ))

                # Estimate cyclomatic complexity
                complexity = sum(
                    1 for n in ast.walk(node)
                    if isinstance(n, (ast.If, ast.While, ast.For, ast.ExceptHandler,
                                      ast.With, ast.Assert, ast.comprehension))
                )
                if complexity > self.config.complexity_threshold:
                    issues.append(DebtIssue(
                        file_path=str(file_path),
                        line_start=node.lineno,
                        line_end=node.end_lineno or node.lineno,
                        category=DebtCategory.COMPLEXITY,
                        severity=Severity.HIGH if complexity > 20 else Severity.MEDIUM,
                        description=f"Function '{node.name}' has high cyclomatic complexity (~{complexity}).",
                        suggestion="Consider breaking this function into smaller, focused units following the Single Responsibility Principle.",
                        code_snippet=f"def {node.name}(...)  # complexity ~{complexity}",
                    ))

        return issues

    async def _llm_scan(self, content: str, file_path: Path) -> tuple[List[DebtIssue], int]:
        """LLM-powered semantic analysis for complex patterns."""
        import json

        # Only send first 200 lines to manage tokens
        snippet = "\n".join(content.splitlines()[:200])

        prompt = f"""File: {file_path.name}

```{file_path.suffix.lstrip('.')}
{snippet}
```

Identify technical debt issues in this code. Focus on non-obvious issues that static analysis would miss.
Return a JSON array of issues (empty array if none found)."""

        try:
            response = await self.llm.complete(
                system=SYSTEM_PROMPT,
                user=prompt,
                max_tokens=2000,
                response_format="json",
            )
            issues_data = json.loads(response.content)
            issues = []
            for item in issues_data:
                try:
                    issues.append(DebtIssue(
                        file_path=str(file_path),
                        line_start=item.get("line_start", 1),
                        line_end=item.get("line_end", 1),
                        category=DebtCategory(item.get("category", "architecture")),
                        severity=SEVERITY_MAP.get(item.get("severity", "medium"), Severity.MEDIUM),
                        description=item.get("description", ""),
                        suggestion=item.get("suggestion", ""),
                        code_snippet=item.get("code_snippet", ""),
                    ))
                except (KeyError, ValueError) as e:
                    logger.debug(f"Skipping malformed issue: {e}")

            return issues, response.tokens_used
        except Exception as e:
            logger.warning(f"LLM scan failed for {file_path}: {e}")
            return [], 0

    def _deduplicate(self, issues: List[DebtIssue]) -> List[DebtIssue]:
        """Remove duplicate issues by (file, line, category)."""
        seen = set()
        result = []
        for issue in issues:
            key = (issue.file_path, issue.line_start, issue.category)
            if key not in seen:
                seen.add(key)
                result.append(issue)
        return result

    def _build_summary(self, files: List[Path], issues: List[DebtIssue]) -> Dict[str, Any]:
        """Build a summary of the codebase for the planner agent."""
        from collections import Counter
        category_counts = Counter(i.category.value for i in issues)
        severity_counts = Counter(i.severity.value for i in issues)
        return {
            "total_files": len(files),
            "total_issues": len(issues),
            "by_category": dict(category_counts),
            "by_severity": dict(severity_counts),
            "most_affected_files": [
                str(f) for f, _ in Counter(i.file_path for i in issues).most_common(5)
            ],
        }

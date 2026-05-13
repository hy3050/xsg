"""
Data models for CodeGuard Agent.
"""

from dataclasses import dataclass, field
from enum import IntEnum
from typing import List, Optional, Dict, Any


class Severity(IntEnum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

    def __str__(self):
        return self.name.lower()


class DebtCategory:
    SECURITY = "security"
    DEPRECATED_API = "deprecated_api"
    DOCUMENTATION = "documentation"
    COMPLEXITY = "complexity"
    DEAD_CODE = "dead_code"
    PERFORMANCE = "performance"
    ARCHITECTURE = "architecture"

    def __init__(self, value: str):
        valid = {
            self.SECURITY, self.DEPRECATED_API, self.DOCUMENTATION,
            self.COMPLEXITY, self.DEAD_CODE, self.PERFORMANCE, self.ARCHITECTURE
        }
        if value not in valid:
            value = self.ARCHITECTURE
        self.value = value

    def __eq__(self, other):
        if isinstance(other, DebtCategory):
            return self.value == other.value
        return self.value == other

    def __hash__(self):
        return hash(self.value)


@dataclass
class DebtIssue:
    """Represents a single technical debt issue."""
    file_path: str
    line_start: int
    line_end: int
    category: DebtCategory
    severity: Severity
    description: str
    suggestion: str
    code_snippet: str = ""
    issue_id: str = ""
    confidence: float = 0.9
    tags: List[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.issue_id:
            import hashlib
            key = f"{self.file_path}:{self.line_start}:{self.category.value}"
            self.issue_id = hashlib.md5(key.encode()).hexdigest()[:8]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.issue_id,
            "file": self.file_path,
            "lines": f"{self.line_start}-{self.line_end}",
            "category": self.category.value,
            "severity": str(self.severity),
            "description": self.description,
            "suggestion": self.suggestion,
            "confidence": self.confidence,
        }


@dataclass
class ScanResult:
    """Output from the Scanner Agent."""
    issues: List[DebtIssue]
    files_scanned: int
    tokens_used: int
    codebase_summary: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CodePatch:
    """A refactored code patch ready for validation and PR submission."""
    issue: DebtIssue
    file_path: str
    original_code: str
    patched_code: str
    patch_description: str
    branch_name: str = ""
    pr_title: str = ""
    pr_body: str = ""
    validation_passed: bool = False


@dataclass
class ValidationResult:
    """Output from the Validator Agent."""
    passed: bool
    patch: CodePatch
    test_output: str = ""
    coverage_delta: float = 0.0
    error: str = ""

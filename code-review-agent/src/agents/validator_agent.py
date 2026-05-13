"""
Validator Agent — Runs tests to verify patches in a closed loop.
"""

import subprocess
import logging
from pathlib import Path

from ..models.debt_issue import CodePatch, ValidationResult

logger = logging.getLogger(__name__)


class ValidatorAgent:
    """
    Validates code patches by:
    1. Applying the patch to a temp copy
    2. Running existing test suite
    3. Checking no regressions introduced
    """

    def __init__(self, repo_path: str):
        self.repo_path = Path(repo_path)

    async def validate(self, patch: CodePatch) -> ValidationResult:
        """Apply patch and run tests. Returns ValidationResult."""
        import shutil
        import tempfile

        # Create temp directory for validation
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                # Copy repo to temp dir
                shutil.copytree(self.repo_path, tmpdir, dirs_exist_ok=True)

                # Apply patch
                target = Path(tmpdir) / Path(patch.file_path).relative_to(self.repo_path)
                original = target.read_text(encoding="utf-8")
                patched = original.replace(patch.original_code, patch.patched_code)
                target.write_text(patched, encoding="utf-8")

                # Run tests
                result = subprocess.run(
                    ["python", "-m", "pytest", "tests/", "-x", "--tb=short", "-q"],
                    cwd=tmpdir,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )

                passed = result.returncode == 0
                return ValidationResult(
                    passed=passed,
                    patch=patch,
                    test_output=result.stdout + result.stderr,
                    error="" if passed else f"Tests failed (exit code {result.returncode})",
                )
            except Exception as e:
                return ValidationResult(
                    passed=False,
                    patch=patch,
                    error=str(e),
                )

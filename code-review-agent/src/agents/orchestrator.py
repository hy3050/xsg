"""
CodeGuard Agent - Main Orchestrator
Coordinates multiple specialized sub-agents for automated code review and tech debt resolution.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path

from .scanner_agent import ScannerAgent
from .planner_agent import PlannerAgent
from .refactor_agent import RefactorAgent
from .validator_agent import ValidatorAgent
from .pr_agent import PRAgent
from ..models.debt_issue import DebtIssue, ScanResult
from ..tools.git_tools import GitTools
from ..tools.llm_client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class OrchestratorConfig:
    """Configuration for the CodeGuard orchestrator."""
    repo_path: str
    github_token: str
    llm_api_key: str
    llm_model: str = "gpt-4o"
    severity_threshold: str = "medium"  # low, medium, high, critical
    auto_pr: bool = False
    max_concurrent_agents: int = 3
    max_tokens_per_run: int = 10_000_000


@dataclass 
class RunResults:
    """Results from a full orchestrator run."""
    total_issues: int = 0
    fixed_issues: int = 0
    pr_urls: List[str] = field(default_factory=list)
    total_tokens: int = 0
    scan_duration_seconds: float = 0.0
    debt_report_path: Optional[str] = None


class CodeGuardOrchestrator:
    """
    Main orchestrator that coordinates the multi-agent pipeline:
    Scanner → Planner → Refactor → Validator → PR Agent
    
    Uses chain-of-thought reasoning to prioritize and fix technical debt
    across entire codebases with closed-loop test verification.
    """

    def __init__(self, config: OrchestratorConfig):
        self.config = config
        self.llm = LLMClient(api_key=config.llm_api_key, model=config.llm_model)
        self.git = GitTools(repo_path=config.repo_path, token=config.github_token)

        # Initialize all sub-agents
        self.scanner = ScannerAgent(llm=self.llm, repo_path=config.repo_path)
        self.planner = PlannerAgent(llm=self.llm)
        self.refactor = RefactorAgent(llm=self.llm)
        self.validator = ValidatorAgent(repo_path=config.repo_path)
        self.pr_agent = PRAgent(git=self.git, llm=self.llm)

        self._token_usage = 0

    async def run_full_cycle(
        self,
        target_branch: str = "main",
        severity_threshold: Optional[str] = None,
        auto_pr: Optional[bool] = None,
        incremental: bool = True,
    ) -> RunResults:
        """
        Execute the complete multi-agent pipeline:
        1. Scan codebase for technical debt
        2. Plan remediation with CoT reasoning
        3. Generate refactored code patches
        4. Validate via automated test execution
        5. Submit GitHub Pull Requests
        """
        import time
        start_time = time.time()
        
        threshold = severity_threshold or self.config.severity_threshold
        should_pr = auto_pr if auto_pr is not None else self.config.auto_pr

        logger.info(f"🚀 Starting CodeGuard full cycle on {self.config.repo_path}")
        logger.info(f"   Severity threshold: {threshold} | Auto PR: {should_pr}")

        results = RunResults()

        # ── Step 1: Scan ──────────────────────────────────────────────────────
        logger.info("🔍 [Step 1/5] Scanner Agent — Analyzing codebase...")
        changed_files = None
        if incremental:
            changed_files = await self.git.get_changed_files(base_branch=target_branch)
            logger.info(f"   Incremental mode: {len(changed_files)} changed files")

        scan_result: ScanResult = await self.scanner.scan(
            files=changed_files,
            severity_threshold=threshold,
        )
        self._token_usage += scan_result.tokens_used
        results.total_issues = len(scan_result.issues)
        logger.info(f"   ✅ Found {results.total_issues} issues across {scan_result.files_scanned} files")

        if not scan_result.issues:
            logger.info("🎉 No issues found! Codebase is clean.")
            results.scan_duration_seconds = time.time() - start_time
            results.total_tokens = self._token_usage
            return results

        # ── Step 2: Plan ──────────────────────────────────────────────────────
        logger.info("🧠 [Step 2/5] Planner Agent — Prioritizing with chain-of-thought...")
        prioritized_issues = await self.planner.prioritize(
            issues=scan_result.issues,
            context=scan_result.codebase_summary,
        )
        self._token_usage += self.planner.last_token_usage
        logger.info(f"   ✅ Prioritized {len(prioritized_issues)} actionable issues")

        # ── Step 3: Refactor ──────────────────────────────────────────────────
        logger.info("🔧 [Step 3/5] Refactor Agent — Generating code patches...")
        patches = []
        for issue in prioritized_issues[:10]:  # Process top 10 per run
            patch = await self.refactor.generate_patch(issue)
            if patch:
                patches.append(patch)
                self._token_usage += self.refactor.last_token_usage
        logger.info(f"   ✅ Generated {len(patches)} code patches")

        # ── Step 4: Validate ──────────────────────────────────────────────────
        logger.info("✅ [Step 4/5] Validator Agent — Running tests in closed loop...")
        valid_patches = []
        for patch in patches:
            validation = await self.validator.validate(patch)
            if validation.passed:
                valid_patches.append(patch)
                logger.info(f"   ✅ Patch for {patch.file_path} validated")
            else:
                logger.warning(f"   ⚠️  Patch for {patch.file_path} failed validation: {validation.error}")
        logger.info(f"   ✅ {len(valid_patches)}/{len(patches)} patches passed validation")

        # ── Step 5: Submit PRs ────────────────────────────────────────────────
        if should_pr and valid_patches:
            logger.info("📬 [Step 5/5] PR Agent — Submitting GitHub Pull Requests...")
            for patch in valid_patches:
                pr_url = await self.pr_agent.submit_pr(
                    patch=patch,
                    base_branch=target_branch,
                )
                if pr_url:
                    results.pr_urls.append(pr_url)
                    results.fixed_issues += 1
                    self._token_usage += self.pr_agent.last_token_usage
            logger.info(f"   ✅ Submitted {len(results.pr_urls)} Pull Requests")

        results.scan_duration_seconds = time.time() - start_time
        results.total_tokens = self._token_usage
        logger.info(f"\n🏁 CodeGuard cycle complete in {results.scan_duration_seconds:.1f}s")
        logger.info(f"   Total tokens used: {results.total_tokens:,}")
        logger.info(f"   Issues fixed: {results.fixed_issues}/{results.total_issues}")

        return results

"""
Example: Run CodeGuard Agent on a sample project directory.
"""

import asyncio
import os
from dotenv import load_dotenv

load_dotenv()


async def main():
    from src.agents.orchestrator import CodeGuardOrchestrator, OrchestratorConfig

    config = OrchestratorConfig(
        repo_path=os.getenv("TARGET_REPO_PATH", "./"),
        github_token=os.getenv("GITHUB_TOKEN", ""),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o"),
        severity_threshold=os.getenv("SEVERITY_THRESHOLD", "medium"),
        auto_pr=os.getenv("AUTO_PR", "false").lower() == "true",
    )

    agent = CodeGuardOrchestrator(config=config)

    print("🚀 Starting CodeGuard Agent...")
    results = await agent.run_full_cycle(
        target_branch="main",
        incremental=True,
    )

    print(f"\n📊 Results:")
    print(f"   Total issues found:  {results.total_issues}")
    print(f"   Issues auto-fixed:   {results.fixed_issues}")
    print(f"   PRs submitted:       {len(results.pr_urls)}")
    print(f"   Tokens consumed:     {results.total_tokens:,}")
    print(f"   Duration:            {results.scan_duration_seconds:.1f}s")

    if results.pr_urls:
        print(f"\n📬 Pull Requests:")
        for url in results.pr_urls:
            print(f"   {url}")


if __name__ == "__main__":
    asyncio.run(main())

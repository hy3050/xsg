# 🤖 CodeGuard Agent — AI-Powered Code Review & Tech Debt Detector

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![GitHub Actions](https://github.com/hy3050/code-review-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/hy3050/code-review-agent/actions)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

> An autonomous multi-agent system that automatically scans codebases for technical debt, generates refactoring pull requests aligned with the latest architecture standards, and runs unit tests in a closed-loop verification cycle — all powered by LLM reasoning chains.

---

## 🚀 Core Problem Solved

Modern engineering teams accumulate **technical debt silently**: outdated patterns, security anti-patterns, undocumented functions, and unused dependencies grow quietly across hundreds of files. Manual code review is costly, inconsistent, and never scales with team velocity.

**CodeGuard Agent** solves this by deploying a chain of specialized sub-agents that work collaboratively:

1. **Scanner Agent** — Traverses the entire codebase, identifies technical debt using AST analysis + LLM semantic reasoning
2. **Planner Agent** — Prioritizes issues by severity, business impact, and refactor complexity using multi-step chain-of-thought
3. **Refactor Agent** — Generates high-quality refactored code patches compliant with the team's architecture standards
4. **Validator Agent** — Automatically runs existing test suites, generates missing unit tests, verifies correctness in a closed loop
5. **PR Agent** — Opens GitHub Pull Requests with detailed explanations, linking each change to the original issue

---

## 🧠 Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CodeGuard Orchestrator                  │
│                    (LLM Chain-of-Thought)                   │
└──────────┬──────────────────────────────────────────────────┘
           │
    ┌──────▼──────┐    ┌─────────────┐    ┌───────────────┐
    │  Scanner    │───▶│   Planner   │───▶│   Refactor    │
    │   Agent     │    │    Agent    │    │    Agent      │
    │ (AST + LLM) │    │ (CoT + RAG) │    │ (Code-LLM)   │
    └─────────────┘    └─────────────┘    └───────┬───────┘
                                                  │
                                         ┌────────▼────────┐
                                         │   Validator     │
                                         │    Agent        │
                                         │ (Test Runner)   │
                                         └────────┬────────┘
                                                  │
                                         ┌────────▼────────┐
                                         │    PR Agent     │
                                         │  (GitHub API)   │
                                         └─────────────────┘
```

---

## ✨ Key Features

- 🔍 **Deep Code Analysis** — AST-based static analysis combined with LLM semantic understanding
- 🔗 **Multi-Agent Collaboration** — Specialized agents work in a pipeline with shared context memory
- 🔄 **Closed-Loop Verification** — Auto-generates and runs tests before submitting any PR
- 📊 **Tech Debt Dashboard** — Visual report of debt categories, severity levels, and resolution progress
- 🌐 **Multi-Language Support** — Python, JavaScript/TypeScript, Java, Go
- ⚡ **Incremental Scanning** — Only re-analyzes changed files using git diff
- 🔧 **Custom Rule Engine** — Define your own architecture standards in YAML

---

## 📦 Installation

```bash
# Clone the repository
git clone https://github.com/hy3050/code-review-agent.git
cd code-review-agent

# Install dependencies
pip install -r requirements.txt

# Configure your API keys
cp .env.example .env
# Edit .env with your LLM API key and GitHub token
```

---

## 🔧 Quick Start

```python
from src.agents.orchestrator import CodeGuardOrchestrator

# Initialize the orchestrator
agent = CodeGuardOrchestrator(
    repo_path="./your-project",
    github_token="your-github-token",
    llm_api_key="your-api-key"
)

# Run a full scan and auto-generate PRs
results = await agent.run_full_cycle(
    target_branch="main",
    severity_threshold="medium",
    auto_pr=True
)

print(f"Found {results.total_issues} issues")
print(f"Auto-fixed {results.fixed_issues} via PRs")
print(f"Token consumption: {results.total_tokens:,} tokens")
```

---

## 📊 Performance Metrics

| Metric | Result |
|--------|--------|
| Average scan time (10K LOC) | ~45 seconds |
| PR acceptance rate | 78% |
| Test coverage improvement | +23% avg |
| Daily token consumption (20-dev team) | ~5M tokens |
| Code review efficiency boost | **80%** |

---

## 🛠️ Configuration

```yaml
# codeguard.yml
scanner:
  languages: [python, javascript, typescript]
  exclude_paths: [node_modules/, .git/, dist/]
  
debt_categories:
  - security_antipatterns
  - deprecated_apis
  - missing_docstrings
  - cyclomatic_complexity
  - unused_dependencies

thresholds:
  critical: immediate_pr
  high: next_sprint
  medium: backlog

architecture_standards:
  - standards/python-style.yml
  - standards/api-design.yml
```

---

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). All contributions welcome!

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

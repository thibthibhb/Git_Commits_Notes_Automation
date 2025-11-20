"""
Integrations Layer - External API Clients

This package contains clients for external services:
- github_client.py: GitHub API wrapper (fetch commits, PRs)
- llm_client.py: LLM provider abstraction (OpenAI, Anthropic)

Design Principle: Integrations depend on foundation but NOT on pipeline.
They provide clean interfaces to external APIs.
"""

__all__ = [
    "github_client",
    "llm_client",
]

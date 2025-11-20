"""
Foundation Layer - Core Data Structures and Configuration

This package contains the foundational components that everything else depends on:
- models.py: Pydantic data models (GitCommit, ReleaseNote, etc.)
- config.py: Configuration management (loading from .env, YAML)
- utils.py: Shared utilities (logging, retry, rate limiting)

Design Principle: Foundation has NO dependencies on other project packages.
It only depends on external libraries (pydantic, structlog, etc.)
"""

__all__ = [
    "models",
    "config",
    "utils",
]

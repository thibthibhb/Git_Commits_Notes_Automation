"""
Pipeline Layer - Core Business Logic

This package contains the workflow stages that process data:
- filter.py: Rule-based commit filtering
- harvester.py: Orchestrates commit extraction from GitHub
- classifier.py: Parallel LLM-powered classification
- reviewer.py: Human-in-the-loop review interface
- publisher.py: Markdown and JSON output generation

Design Principle: Pipeline stages depend on foundation and integrations.
Each stage is autonomous and can be tested independently.
"""

__all__ = [
    "filter",
    "harvester",
    "classifier",
    "reviewer",
    "publisher",
]

"""
Commit classifier using LLM
"""
import asyncio
import structlog
from typing import List

from foundation.config import Config
from foundation.models import ChangeType, GitCommit, ReleaseNote
from integrations.llm_client import LLMClient

logger = structlog.get_logger(__name__)


class Classifier:
    """Classifies commits using LLM"""

    def __init__(self, config: Config):
        self.config = config
        self.llm_client = LLMClient(config)

    async def classify_commits(
        self,
        commits: List[GitCommit],
        min_confidence_threshold: float = 0.7
    ) -> List[ReleaseNote]:
        """Classify all commits in parallel using LLM."""
        logger.info("classification_started", commit_count=len(commits))

        # Classify all commits in parallel
        tasks = [
            self._classify_single_commit(commit)
            for commit in commits
        ]

        notes = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle errors
        valid_notes = []
        for i, result in enumerate(notes):
            if isinstance(result, Exception):
                logger.error("classification_failed", sha=commits[i].short_sha, error=str(result))
                # Create fallback note
                valid_notes.append(self._create_fallback_note(commits[i], str(result)))
            else:
                valid_notes.append(result)

        logger.info("classification_completed", note_count=len(valid_notes))
        return valid_notes

    async def _classify_single_commit(self, commit: GitCommit) -> ReleaseNote:
        """Classify a single commit"""
        # Get classification from LLM
        classification = await self.llm_client.classify_commit(
            commit_message=commit.message,
            commit_files=commit.files_changed,
        )

        # Generate user-facing text
        generated = await self.llm_client.generate_release_note(
            commit_message=commit.message,
            change_type=classification.change_type,
        )

        # Create release note
        return ReleaseNote(
            id=commit.sha,
            title=generated["title"],
            description=generated["description"],
            change_type=classification.change_type,
            author=commit.author,
            classification=classification,
            reviewed=False,
        )

    def _create_fallback_note(self, commit: GitCommit, error: str) -> ReleaseNote:
        """Create fallback note when classification fails"""
        return ReleaseNote(
            id=commit.sha,
            title=commit.subject[:100],
            description=f"Classification failed: {error}. Requires manual review.",
            change_type=ChangeType.UNKNOWN,
            author=commit.author,
            classification=None,
            reviewed=False,
        )

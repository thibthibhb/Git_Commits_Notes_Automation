"""Fetch commits from GitHub between two Git refs."""

import structlog
from typing import List

from foundation.config import Config
from foundation.models import GitCommit, WorkflowConfig
from integrations.github_client import GitHubClient

logger = structlog.get_logger(__name__)


class Harvester:
    """Fetches commits from GitHub via GitHubClient."""

    def __init__(self, config: Config):
        self.config = config
        self.github_client = GitHubClient(config)  # Handles auth and API calls

    async def harvest_commits(self, workflow_config: WorkflowConfig) -> List[GitCommit]:
        """Fetch commits between from_ref and to_ref."""
        logger.info(
            "harvest_started",
            repository=workflow_config.repository,
            from_ref=workflow_config.from_ref,
            to_ref=workflow_config.to_ref,
        )

        commits = await self.github_client.fetch_commits(
            repository=workflow_config.repository,
            from_ref=workflow_config.from_ref,
            to_ref=workflow_config.to_ref,
        )

        # TODO: Add commit message cleaning (remove noise, normalize whitespace)
        cleaned_commits = commits

        logger.info(
            "harvest_completed",
            total_commits=len(cleaned_commits),
            repository=workflow_config.repository,
        )

        return cleaned_commits
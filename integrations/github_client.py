"""Fetch commits from GitHub repositories using PyGithub."""

from datetime import datetime
from typing import List, Optional

import structlog
from github import Github, GithubException
from github.Repository import Repository
from github.Commit import Commit

from foundation.config import Config
from foundation.models import GitCommit


logger = structlog.get_logger(__name__)


class GitHubClient:
    """Fetch commits from GitHub repositories with authentication and pagination."""

    def __init__(self, config: Config):
        """Initialize with config containing GitHub token."""
        self.config = config
        self.github = Github(
            config.github_token,
            base_url=config.github_api_url,
            per_page=100,
        )

        # Verify authentication
        try:
            user = self.github.get_user()
            logger.info("github_authenticated", user=user.login)
        except GithubException as e:
            logger.error("github_auth_failed", error=str(e))
            raise

    async def fetch_commits(
        self,
        repository: str,
        from_ref: str,
        to_ref: str,
    ) -> List[GitCommit]:
        """Fetch commits between two refs, ordered chronologically."""
        logger.info(
            "fetching_commits",
            repository=repository,
            from_ref=from_ref,
            to_ref=to_ref,
        )

        # Get repository object
        try:
            repo = self.github.get_repo(repository)
        except GithubException as e:
            logger.error("repository_not_found", repository=repository, error=str(e))
            raise ValueError(f"Repository '{repository}' not found: {e}")

        # Get commit SHAs for both refs
        try:
            from_sha = self._resolve_ref(repo, from_ref)
            to_sha = self._resolve_ref(repo, to_ref)
        except GithubException as e:
            logger.error("ref_resolution_failed", from_ref=from_ref, to_ref=to_ref, error=str(e))
            raise ValueError(f"Failed to resolve refs: {e}")

        logger.debug("refs_resolved", from_sha=from_sha[:7], to_sha=to_sha[:7])

        # Fetch commits using comparison API
        # This is more efficient than iterating all commits and filtering
        try:
            comparison = repo.compare(from_sha, to_sha)
        except GithubException as e:
            logger.error("comparison_failed", error=str(e))
            raise ValueError(f"Failed to compare refs: {e}")

        commits = []
        for gh_commit in comparison.commits:
            git_commit = self._convert_github_commit(gh_commit)
            commits.append(git_commit)

        logger.info("commits_fetched", count=len(commits), repository=repository)

        # Sort chronologically (oldest first)
        commits.sort(key=lambda c: c.timestamp)

        return commits

    def _resolve_ref(self, repo: Repository, ref: str) -> str:
        """Resolve ref (tag, branch, SHA) to 40-character commit SHA."""
        # If it's already a full SHA (40 hex chars), return as-is
        if len(ref) == 40 and all(c in "0123456789abcdef" for c in ref.lower()):
            return ref

        # Try to get commit directly (works for SHAs, branches, tags)
        try:
            commit = repo.get_commit(ref)
            return commit.sha
        except GithubException:
            # If that fails, try as branch
            try:
                branch = repo.get_branch(ref)
                return branch.commit.sha
            except GithubException:
                # Finally, try as tag
                try:
                    # Tags are returned as Git refs like "refs/tags/v1.0.0"
                    tags = repo.get_tags()
                    for tag in tags:
                        # Case-insensitive comparison for better UX
                        if tag.name.lower() == ref.lower():
                            return tag.commit.sha

                    # If not found, list some available tags for better error message
                    available_tags = [tag.name for tag in list(tags)[:10]]
                    tags_str = ", ".join(available_tags) if available_tags else "No tags found"
                    raise ValueError(
                        f"Tag '{ref}' not found. Available tags (sample): {tags_str}"
                    )
                except GithubException as e:
                    raise ValueError(f"Could not resolve ref '{ref}': {e}")

    def _convert_github_commit(self, gh_commit: Commit) -> GitCommit:
        """Convert PyGithub Commit to GitCommit model with validation."""
        message = gh_commit.commit.message
        author_name = gh_commit.commit.author.name if gh_commit.commit.author else "Unknown"
        author_email = gh_commit.commit.author.email if gh_commit.commit.author else None
        timestamp = gh_commit.commit.author.date if gh_commit.commit.author else datetime.utcnow()
        files_changed = [f.filename for f in gh_commit.files] if gh_commit.files else []  # → ["file1.py", "file2.py"]
        conventional_type, conventional_scope = self._parse_conventional_commit(message)
        breaking_change = "BREAKING CHANGE" in message or "BREAKING-CHANGE" in message  # → True/False

        return GitCommit(
            sha=gh_commit.sha,
            message=message,
            author=author_name,
            author_email=author_email,
            timestamp=timestamp,
            files_changed=files_changed,
            conventional_type=conventional_type,
            conventional_scope=conventional_scope,
            breaking_change=breaking_change,
        )

    def _parse_conventional_commit(self, message: str) -> tuple[Optional[str], Optional[str]]:
        """Parse conventional commit format (type/scope) from message."""
        import re

        subject = message.split("\n")[0].strip()
        pattern = r"^(\w+)(?:\(([^\)]+)\))?: .+"
        match = re.match(pattern, subject)

        if match:
            commit_type = match.group(1)  # → "feat", "fix", etc.
            scope = match.group(2) if match.group(2) else None  # → "auth", "api", etc.
            return (commit_type, scope)

        return (None, None)

    def get_repository_info(self, repository: str) -> dict:
        """Get repository metadata (name, description, stars, default_branch)."""
        try:
            repo = self.github.get_repo(repository)
            return {
                "name": repo.name,
                "full_name": repo.full_name,
                "description": repo.description,
                "stars": repo.stargazers_count,
                "default_branch": repo.default_branch,
            }
        except GithubException as e:
            logger.error("repository_info_failed", repository=repository, error=str(e))
            raise ValueError(f"Failed to get repository info: {e}")

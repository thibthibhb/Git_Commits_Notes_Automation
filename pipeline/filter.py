"""Apply regex-based rules to filter commits before LLM classification."""

import re
from typing import List

import structlog

from foundation.models import FilterRule, GitCommit


logger = structlog.get_logger(__name__)


class CommitFilter:
    """Applies regex rules to filter commits (exclusion rules first, then inclusion rules)."""

    def __init__(self, rules: List[FilterRule]):
        """Initialize filter with pre-compiled regex patterns."""
        self.rules = rules
        self._compiled_patterns = {}

        for rule in rules:
            flags = 0 if rule.case_sensitive else re.IGNORECASE
            self._compiled_patterns[rule.name] = re.compile(rule.pattern, flags)

        logger.info("filter_initialized", rule_count=len(rules))

    def filter_commits(self, commits: List[GitCommit]) -> List[GitCommit]:
        """Apply all filtering rules and return filtered commits."""
        logger.info("filtering_started", initial_count=len(commits))

        filtered = []
        excluded_count = 0

        for commit in commits:
            if self._should_include(commit):
                filtered.append(commit)
            else:
                excluded_count += 1

        logger.info(
            "filtering_completed",
            initial_count=len(commits),
            filtered_count=len(filtered),
            excluded_count=excluded_count,
        )

        return filtered

    def _should_include(self, commit: GitCommit) -> bool:
        """Check exclusion rules first, then inclusion rules if any."""
        for rule in self.rules:
            pattern = self._compiled_patterns[rule.name]

            # Get field value to match against
            field_value = self._get_field_value(commit, rule.field)

            # Check if pattern matches
            matches = pattern.search(field_value) is not None

            if matches and rule.action == "exclude":
                logger.debug(
                    "commit_excluded",
                    rule=rule.name,
                    sha=commit.short_sha,
                    field=rule.field,
                )
                return False

        # If we get here, no exclusion rules matched
        # Check if there are any inclusion rules
        inclusion_rules = [r for r in self.rules if r.action == "include"]

        if inclusion_rules:
            # At least one inclusion rule must match
            for rule in inclusion_rules:
                pattern = self._compiled_patterns[rule.name]
                field_value = self._get_field_value(commit, rule.field)

                if pattern.search(field_value):
                    logger.debug(
                        "commit_included",
                        rule=rule.name,
                        sha=commit.short_sha,
                        field=rule.field,
                    )
                    return True

            # No inclusion rules matched
            logger.debug("commit_excluded_no_inclusion_match", sha=commit.short_sha)
            return False

        # No exclusion matched, no inclusion rules exist → include
        return True

    def _get_field_value(self, commit: GitCommit, field: str) -> str:
        """Extract field value from commit for pattern matching."""
        if field == "message":
            return commit.message
        elif field == "author":
            return commit.author
        elif field == "files_changed":
            return "\n".join(commit.files_changed)  # → "path1\npath2\npath3"
        else:
            raise ValueError(f"Invalid filter field: {field}")


def create_default_filters() -> List[FilterRule]:
    """Create default filters (merge commits, CI, deps, formatting)."""
    return [
        FilterRule(
            name="exclude_merge_commits",
            field="message",
            pattern=r"^Merge (pull request|branch|remote-tracking branch)",
            action="exclude",
            case_sensitive=False,
        ),
        FilterRule(
            name="exclude_ci_changes",
            field="files_changed",
            pattern=r"\.(github|gitlab-ci|circleci|travis)\/",
            action="exclude",
            case_sensitive=False,
        ),
        FilterRule(
            name="exclude_dependency_updates",
            field="message",
            pattern=r"^(bump|update|upgrade) (dependencies|deps|packages)",
            action="exclude",
            case_sensitive=False,
        ),
        FilterRule(
            name="exclude_formatting_changes",
            field="message",
            pattern=r"^(format|prettier|eslint|lint):",
            action="exclude",
            case_sensitive=False,
        ),
    ]

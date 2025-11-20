"""
Core data models using Pydantic for type-safe validation and serialization.
"""

from __future__ import annotations  # Enable forward references for type hints

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ChangeType(str, Enum):
    """Classification categories: feature, bug_fix, internal, unknown."""

    FEATURE = "feature"
    BUG_FIX = "bug_fix"
    INTERNAL = "internal"
    UNKNOWN = "unknown"

    @classmethod
    def user_facing_types(cls) -> List["ChangeType"]:
        """Return only change types that should appear in public release notes."""
        return [cls.FEATURE, cls.BUG_FIX]


class ReviewAction(str, Enum):
    """Reviewer actions: approve, edit, recategorize, remove, request_info, skip."""

    APPROVE = "approve"
    EDIT = "edit"
    RECATEGORIZE = "recategorize"
    REMOVE = "remove"
    REQUEST_INFO = "request_info"
    SKIP = "skip"


class GitCommit(BaseModel):
    """Git commit with metadata. Immutable to prevent accidental mutations."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    sha: str = Field(
        ...,
        min_length=7,
        max_length=40,
        description="Git commit SHA (7-40 hex chars)",
    )

    message: str = Field(..., min_length=1, description="Full commit message")
    author: str = Field(..., min_length=1, description="Commit author name")
    author_email: Optional[str] = Field(default=None, description="Author email")
    timestamp: datetime = Field(..., description="When commit was authored")
    files_changed: List[str] = Field(default_factory=list, description="Modified file paths")
    conventional_type: Optional[str] = Field(default=None, description="Conventional commit type (feat, fix, etc.)")
    conventional_scope: Optional[str] = Field(default=None, description="Conventional commit scope")
    breaking_change: bool = Field(default=False, description="BREAKING CHANGE footer present")

    @field_validator("sha")
    @classmethod
    def validate_sha(cls, v: str) -> str:
        """Validate SHA is hexadecimal."""
        if not all(c in "0123456789abcdef" for c in v.lower()):
            raise ValueError(f"SHA must be hexadecimal, got: {v}")
        return v.lower()

    @property
    def short_sha(self) -> str:
        """Short SHA for display (first 7 chars)."""
        return self.sha[:7]

    @property
    def subject(self) -> str:
        """Extract commit subject (first line)."""
        return self.message.split("\n")[0].strip()

    @property
    def body(self) -> Optional[str]:
        """Extract commit body (everything after first line)."""
        lines = self.message.split("\n")
        if len(lines) <= 1:
            return None
        body_text = "\n".join(lines[1:]).strip()
        return body_text if body_text else None




class ClassificationResult(BaseModel):
    """LLM classification result with confidence score and reasoning."""

    model_config = ConfigDict(protected_namespaces=())

    change_type: ChangeType = Field(..., description="Classified category")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score (0.0-1.0)")
    reasoning: str = Field(..., description="LLM's explanation for classification")
    model_used: str = Field(..., description="LLM model name")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Classification timestamp")

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        """Ensure confidence in valid range."""
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"Confidence must be in [0.0, 1.0], got {v}")
        return v


class ReleaseNote(BaseModel):
    """Release note entry with classification and review metadata."""

    id: str = Field(..., description="Unique identifier (commit SHA or PR number)")
    title: str = Field(..., min_length=5, max_length=200, description="User-facing title")
    description: str = Field(..., min_length=10, description="User explanation")
    change_type: ChangeType = Field(..., description="Category for grouping")
    author: str = Field(..., description="Original contributor")
    classification: Optional[ClassificationResult] = Field(default=None, description="LLM classification metadata")
    reviewed: bool = Field(default=False, description="Human reviewed?")
    review_action: Optional[ReviewAction] = Field(default=None, description="Review action taken")
    review_notes: Optional[str] = Field(default=None, description="Reviewer comments")

    @model_validator(mode="after")
    def validate_review_consistency(self) -> "ReleaseNote":
        """Ensure review fields are consistent."""
        if self.reviewed and self.review_action is None:
            raise ValueError("review_action required when reviewed=True")
        if not self.reviewed and self.review_action is not None:
            raise ValueError("Cannot set review_action when reviewed=False")
        return self




class FilterRule(BaseModel):
    """Regex-based rule for filtering commits."""

    name: str = Field(..., description="Rule name")
    field: Literal["message", "author", "files_changed"] = Field(..., description="Commit field to match")
    pattern: str = Field(..., description="Regex pattern")
    action: Literal["include", "exclude"] = Field(..., description="Include or exclude matches")
    case_sensitive: bool = Field(default=False, description="Case-sensitive matching")


class WorkflowConfig(BaseModel):
    """Configuration for release notes generation workflow."""

    repository: str = Field(..., description="Repository in 'owner/repo' format")
    from_ref: str = Field(..., description="Starting Git ref (tag, branch, or commit)")
    to_ref: str = Field(..., description="Ending Git ref")
    filter_rules: List[FilterRule] = Field(default_factory=list, description="Commit filtering rules")
    classify_with_llm: bool = Field(default=True, description="Use LLM for classification")
    min_confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0, description="Minimum confidence threshold")
    target_audience: str = Field(default="end_users", description="Target audience (affects tone)")
    max_description_length: int = Field(default=500, gt=0, description="Max description length")
    output_format: Literal["markdown", "json"] = Field(default="markdown")
    group_by_type: bool = Field(default=True, description="Group by ChangeType")


class WorkflowState(BaseModel):
    """Tracks pipeline progress: harvest → filter → classify → review → publish."""

    workflow_id: str = Field(default_factory=lambda: datetime.utcnow().strftime("%Y%m%d_%H%M%S"), description="Run ID")
    config: WorkflowConfig = Field(..., description="Workflow configuration")
    harvested_commits: List[GitCommit] = Field(default_factory=list, description="Raw commits from Git")
    filtered_commits: List[GitCommit] = Field(default_factory=list, description="After filtering")
    classified_notes: List[ReleaseNote] = Field(default_factory=list, description="After LLM classification")
    reviewed_notes: List[ReleaseNote] = Field(default_factory=list, description="After human review")
    published_at: Optional[datetime] = Field(default=None, description="Publication timestamp")
    published_url: Optional[str] = Field(default=None, description="URL of published notes")

    @property
    def filter_rate(self) -> float:
        """Percentage of commits filtered out."""
        if not self.harvested_commits:
            return 0.0
        return 1.0 - (len(self.filtered_commits) / len(self.harvested_commits))

    @property
    def review_completion_rate(self) -> float:
        """Percentage of notes that have been reviewed."""
        if not self.classified_notes:
            return 0.0
        reviewed_count = sum(1 for note in self.classified_notes if note.reviewed)
        return reviewed_count / len(self.classified_notes)

"""Generates markdown release notes from reviewed entries."""

from datetime import datetime
from pathlib import Path
from typing import List

import structlog

from foundation.models import ChangeType, ReleaseNote, WorkflowConfig


logger = structlog.get_logger(__name__)


class Publisher:
    """Publishes release notes to markdown format."""

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def publish(
        self,
        notes: List[ReleaseNote],
        workflow_config: WorkflowConfig,
        output_filename: str = "RELEASE_NOTES.md"
    ) -> Path:
        """Generate and save markdown release notes."""
        logger.info("publishing_started", note_count=len(notes))

        # Filter out internal changes (not user-facing)
        user_facing_notes = [
            n for n in notes
            if n.change_type in ChangeType.user_facing_types()
        ]

        # Generate markdown content
        markdown = self._generate_markdown(user_facing_notes, workflow_config)

        # Write to file
        output_path = self.output_dir / output_filename
        output_path.write_text(markdown, encoding="utf-8")

        logger.info(
            "publishing_completed",
            output_path=str(output_path),
            total_notes=len(notes),
            user_facing=len(user_facing_notes),
        )

        return output_path

    def _generate_markdown(
        self,
        notes: List[ReleaseNote],
        workflow_config: WorkflowConfig
    ) -> str:
        """Generate markdown content from notes."""
        # Header
        lines = [
            f"# Release Notes: {workflow_config.from_ref} to {workflow_config.to_ref}",
            "",
            f"**Repository:** {workflow_config.repository}",
            f"**Generated:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            "",
            "---",
            "",
        ]

        # Group by change type
        if workflow_config.group_by_type:
            features = [n for n in notes if n.change_type == ChangeType.FEATURE]
            bug_fixes = [n for n in notes if n.change_type == ChangeType.BUG_FIX]

            if features:
                lines.append("## Features")
                lines.append("")
                for note in features:
                    lines.extend(self._format_note(note))
                lines.append("")

            if bug_fixes:
                lines.append("## Bug Fixes")
                lines.append("")
                for note in bug_fixes:
                    lines.extend(self._format_note(note))
                lines.append("")
        else:
            # Ungrouped: list all notes chronologically
            for note in notes:
                lines.extend(self._format_note(note))
            lines.append("")

        # Footer
        lines.extend([
            "---",
            "",
            f"*Total changes: {len(notes)}*",
            "",
            f"*Generated with Release Notes Automation*",
        ])

        return "\n".join(lines)

    def _format_note(self, note: ReleaseNote) -> List[str]:
        """
        Format a single note as markdown.

        Args:
            note: Release note to format

        Returns:
            List of markdown lines
        """
        lines = [
            f"### {note.title}",
            "",
            note.description,
            "",
            f"*By: {note.author}*",
            "",
        ]

        # Add review notes if present (for documentation owner)
        if note.review_notes:
            lines.extend([
                f"> **Review Note:** {note.review_notes}",
                "",
            ])

        return lines

    def generate_json_export(
        self,
        notes: List[ReleaseNote],
        output_filename: str = "release_notes.json"
    ) -> Path:
        """Export release notes as JSON."""
        import json

        output_path = self.output_dir / output_filename

        # Convert to JSON-serializable format
        data = {
            "generated_at": datetime.utcnow().isoformat(),
            "count": len(notes),
            "notes": [note.model_dump(mode="json") for note in notes],
        }

        output_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        logger.info("json_export_completed", output_path=str(output_path))

        return output_path

    def publish_mkdocs(
        self,
        notes: List[ReleaseNote],
        workflow_config: WorkflowConfig,
    ) -> Path:
        """Publish release notes as single-page MkDocs site."""
        import subprocess

        # Create docs directory
        docs_dir = Path("docs")
        docs_dir.mkdir(exist_ok=True)

        # Generate single page with all content
        user_facing_notes = [
            n for n in notes
            if n.change_type in ChangeType.user_facing_types()
        ]
        markdown = self._generate_markdown(user_facing_notes, workflow_config)
        (docs_dir / "index.md").write_text(markdown, encoding="utf-8")

        # Build MkDocs site
        try:
            subprocess.run(["mkdocs", "build"], check=True, capture_output=True)
            return Path("site")
        except (subprocess.CalledProcessError, FileNotFoundError):
            logger.warning("MkDocs build failed or not installed")
            return docs_dir

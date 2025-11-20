"""Interactive CLI for reviewing and editing release notes."""

from typing import List, Optional

import structlog
import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from foundation.models import ReleaseNote, ReviewAction, ChangeType


logger = structlog.get_logger(__name__)
console = Console()


class Reviewer:
    """Interactive reviewer for release notes with approve/edit/remove/recategorize actions."""

    def __init__(self):
        """Initialize reviewer."""
        pass

    async def review_notes(self, notes: List[ReleaseNote]) -> List[ReleaseNote]:
        """Interactive review session for all notes. Returns reviewed notes (some may be removed)."""
        console.print("\n[bold cyan]Release Notes Review[/bold cyan]\n")
        console.print(f"Total notes to review: {len(notes)}\n")

        reviewed_notes = []

        for i, note in enumerate(notes, 1):
            console.rule(f"[bold]Note {i}/{len(notes)}[/bold]")

            # Display note details
            self._display_note(note)

            # Get review action
            action = await self._prompt_review_action(note)

            if action == ReviewAction.APPROVE:
                note_updated = note.model_copy(update={"reviewed": True, "review_action": action})
                reviewed_notes.append(note_updated)
                console.print("[green]✓ Approved[/green]\n")

            elif action == ReviewAction.EDIT:
                edited_note = await self._edit_note(note)
                reviewed_notes.append(edited_note)
                console.print("[yellow]✎ Edited[/yellow]\n")

            elif action == ReviewAction.RECATEGORIZE:
                recategorized_note = await self._recategorize_note(note)
                reviewed_notes.append(recategorized_note)
                console.print("[yellow]↻ Recategorized[/yellow]\n")

            elif action == ReviewAction.REMOVE:
                console.print("[red]✗ Removed[/red]\n")
                # Don't add to reviewed_notes

            elif action == ReviewAction.REQUEST_INFO:
                info_note = await self._request_info(note)
                reviewed_notes.append(info_note)
                console.print("[blue]⚠ Info requested[/blue]\n")

            elif action == ReviewAction.SKIP:
                reviewed_notes.append(note)  # Add as-is, not marked as reviewed
                console.print("[dim]○ Skipped[/dim]\n")

        console.print(f"\n[bold green]✓ Review complete![/bold green]")
        console.print(f"Approved: {len(reviewed_notes)}/{len(notes)}")
        console.print(f"Removed: {len(notes) - len(reviewed_notes)}\n")

        return reviewed_notes

    def _display_note(self, note: ReleaseNote) -> None:
        """Display note with metadata, title, and reasoning."""
        # Build info table
        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column("Field", style="cyan")
        table.add_column("Value")

        table.add_row("ID", note.id[:12] + "...")
        table.add_row("Author", note.author)
        table.add_row("Category", f"[bold]{note.change_type.value}[/bold]")

        if note.classification:
            confidence_color = "green" if note.classification.confidence >= 0.7 else "yellow"
            table.add_row(
                "Confidence",
                f"[{confidence_color}]{note.classification.confidence:.2f}[/{confidence_color}]"
            )

        console.print(table)
        console.print()

        # Display title and description
        console.print(Panel(
            f"[bold]{note.title}[/bold]\n\n{note.description}",
            title="Release Note",
            border_style="blue"
        ))

        # Display classification reasoning if available
        if note.classification and note.classification.reasoning:
            console.print(f"\n[dim]Reasoning: {note.classification.reasoning}[/dim]")

        console.print()

    async def _prompt_review_action(self, note: ReleaseNote) -> ReviewAction:
        """Prompt user to choose review action."""
        choices = [
            questionary.Choice("✓ Approve", value=ReviewAction.APPROVE),
            questionary.Choice("✎ Edit title/description", value=ReviewAction.EDIT),
            questionary.Choice("↻ Recategorize", value=ReviewAction.RECATEGORIZE),
            questionary.Choice("✗ Remove", value=ReviewAction.REMOVE),
            questionary.Choice("⚠ Request info from author", value=ReviewAction.REQUEST_INFO),
            questionary.Choice("○ Skip (review later)", value=ReviewAction.SKIP),
        ]

        action = await questionary.select(
            "What would you like to do?",
            choices=choices,
        ).ask_async()

        return action

    async def _edit_note(self, note: ReleaseNote) -> ReleaseNote:
        """Edit title and description interactively."""
        console.print("[yellow]✎ Edit mode[/yellow]")

        new_title = await questionary.text("Title:", default=note.title).ask_async()
        new_description = await questionary.text("Description:", default=note.description, multiline=True).ask_async()
        review_notes = await questionary.text("Review notes (optional):", default="").ask_async()

        return note.model_copy(update={
            "title": new_title,
            "description": new_description,
            "reviewed": True,
            "review_action": ReviewAction.EDIT,
            "review_notes": review_notes if review_notes else None,
        })

    async def _recategorize_note(self, note: ReleaseNote) -> ReleaseNote:
        """Change note category."""
        console.print("[yellow]↻ Recategorize mode[/yellow]")

        new_type = await questionary.select(
            "Select new category:",
            choices=[
                questionary.Choice("Feature", value=ChangeType.FEATURE),
                questionary.Choice("Bug Fix", value=ChangeType.BUG_FIX),
                questionary.Choice("Internal (will be filtered)", value=ChangeType.INTERNAL),
            ],
        ).ask_async()

        review_notes = await questionary.text("Reason for recategorization (optional):", default="").ask_async()

        return note.model_copy(update={
            "change_type": new_type,
            "reviewed": True,
            "review_action": ReviewAction.RECATEGORIZE,
            "review_notes": review_notes if review_notes else None,
        })

    async def _request_info(self, note: ReleaseNote) -> ReleaseNote:
        """Mark note as needing info from author."""
        console.print("[blue]⚠ Request information mode[/blue]")

        question = await questionary.text("What information do you need from the author?", multiline=True).ask_async()

        return note.model_copy(update={
            "reviewed": True,
            "review_action": ReviewAction.REQUEST_INFO,
            "review_notes": f"INFO REQUESTED: {question}",
        })

    def print_summary(self, notes: List[ReleaseNote]) -> None:
        """Print summary grouped by change type."""
        features = [n for n in notes if n.change_type == ChangeType.FEATURE]
        bug_fixes = [n for n in notes if n.change_type == ChangeType.BUG_FIX]
        internal = [n for n in notes if n.change_type == ChangeType.INTERNAL]

        console.print("\n[bold cyan]Review Summary[/bold cyan]\n")

        table = Table()
        table.add_column("Category", style="cyan")
        table.add_column("Count", justify="right")

        table.add_row("Features", str(len(features)))
        table.add_row("Bug Fixes", str(len(bug_fixes)))
        table.add_row("Internal", str(len(internal)))
        table.add_row("[bold]Total[/bold]", f"[bold]{len(notes)}[/bold]")

        console.print(table)
        console.print()

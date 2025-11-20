"""
Release Notes Automation CLI

Main entry point orchestrating the complete workflow:
1. Harvest commits from GitHub between refs
2. Filter commits using configurable rules
3. Classify commits with LLM (features vs bug fixes)
4. Generate user-facing release notes
5. Human review interface
6. Publish markdown output

Usage:
    python main.py --repo getlago/lago --from v0.1.0 --to v0.2.0
"""

import asyncio
from pathlib import Path

import click
from rich.console import Console

from foundation.config import load_config
from foundation.models import WorkflowConfig, WorkflowState
from foundation.utils import setup_logger, translate_text
from pipeline.harvester import Harvester
from pipeline.filter import CommitFilter, create_default_filters
from pipeline.classifier import Classifier
from pipeline.reviewer import Reviewer
from pipeline.publisher import Publisher


console = Console()


@click.command()
@click.option(
    "--repo",
    required=True,
    help="GitHub repository in 'owner/repo' format (e.g., 'getlago/lago')",
)
@click.option(
    "--from-ref",
    "from_ref",
    required=True,
    help="Starting Git ref (tag, branch, or SHA)",
)
@click.option(
    "--to-ref",
    "to_ref",
    required=True,
    help="Ending Git ref (tag, branch, or SHA)",
)
@click.option(
    "--output-dir",
    default="./output",
    type=click.Path(),
    help="Directory for output files (default: ./output)",
)
@click.option(
    "--skip-review",
    is_flag=True,
    default=False,
    help="Skip human review step (use with caution)",
)
@click.option(
    "--translate",
    default=None,
    type=click.Choice(["fr", "es", "de", "it", "pt"], case_sensitive=False),
    help="Translate to language (fr=French, es=Spanish, de=German, it=Italian, pt=Portuguese)",
)
@click.option(
    "--mkdocs",
    is_flag=True,
    default=False,
    help="Generate MkDocs site (requires mkdocs and mkdocs-material installed)",
)
@click.option(
    "--log-level",
    default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    help="Logging level",
)
def main(
    repo: str,
    from_ref: str,
    to_ref: str,
    output_dir: str,
    skip_review: bool,
    translate: str,
    mkdocs: bool,
    log_level: str,
):
    """
    Generate release notes from Git history using LLM classification.

    Example:
        python main.py --repo getlago/lago --from v0.1.0 --to v0.2.0

    This will:
    1. Fetch commits between v0.1.0 and v0.2.0 from getlago/lago
    2. Filter out non-user-facing changes
    3. Classify commits as features or bug fixes using LLM
    4. Open interactive review interface
    5. Generate RELEASE_NOTES.md in output directory
    """
    # Setup logging
    logger = setup_logger(__name__, level=log_level)

    console.print("\n[bold cyan]Release Notes Automation[/bold cyan]\n")

    # Run async workflow
    asyncio.run(run_workflow(
        repository=repo,
        from_ref=from_ref,
        to_ref=to_ref,
        output_dir=Path(output_dir),
        skip_review=skip_review,
        translate=translate,
        mkdocs=mkdocs,
        logger=logger,
    ))


async def run_workflow(
    repository: str,
    from_ref: str,
    to_ref: str,
    output_dir: Path,
    skip_review: bool,
    translate: str,
    mkdocs: bool,
    logger,
):
    """Execute complete pipeline: Harvest → Filter → Classify → Review → Publish."""
    try:
        # Load configuration
        console.print("Loading configuration...")
        config = load_config()

        # Create workflow configuration
        workflow_config = WorkflowConfig(
            repository=repository,
            from_ref=from_ref,
            to_ref=to_ref,
            filter_rules=create_default_filters(),
        )

        # Create workflow state
        state = WorkflowState(config=workflow_config)

        # Step 1: Harvest commits from GitHub
        console.print(f"\n[bold]Step 1: Harvesting commits[/bold]")
        console.print(f"Repository: {repository}")
        console.print(f"Range: {from_ref}..{to_ref}")

        harvester = Harvester(config)
        commits = await harvester.harvest_commits(workflow_config)
        state = state.model_copy(update={"harvested_commits": commits})

        console.print(f"[green]+ Harvested {len(commits)} commits[/green]")

        if len(commits) == 0:
            console.print("[yellow]! No commits found in range. Exiting.[/yellow]")
            return

        # Step 2: Filter commits
        console.print(f"\n[bold]Step 2: Filtering commits[/bold]")

        commit_filter = CommitFilter(workflow_config.filter_rules)
        filtered_commits = commit_filter.filter_commits(commits)
        state = state.model_copy(update={"filtered_commits": filtered_commits})

        console.print(f"[green]+ {len(filtered_commits)} commits after filtering[/green]")
        console.print(f"[dim]Filtered out: {len(commits) - len(filtered_commits)} commits[/dim]")

        if len(filtered_commits) == 0:
            console.print("[yellow]! No commits remaining after filtering. Exiting.[/yellow]")
            return

        # Step 3: Classify commits with LLM
        console.print(f"\n[bold]Step 3: Classifying commits with LLM[/bold]")
        console.print("[dim]This may take a few minutes...[/dim]")

        classifier = Classifier(config)
        classified_notes = await classifier.classify_commits(
            filtered_commits,
            min_confidence_threshold=workflow_config.min_confidence_threshold
        )
        state = state.model_copy(update={"classified_notes": classified_notes})

        console.print(f"[green]+ Classified {len(classified_notes)} commits[/green]")

        # Show classification summary
        features = sum(1 for n in classified_notes if n.change_type.value == "feature")
        bug_fixes = sum(1 for n in classified_notes if n.change_type.value == "bug_fix")
        internal = sum(1 for n in classified_notes if n.change_type.value == "internal")
        console.print(f"  Features: {features}")
        console.print(f"  Bug Fixes: {bug_fixes}")
        console.print(f"  Internal: {internal}")

        # Step 4: Human review
        if skip_review:
            console.print(f"\n[yellow]! Skipping human review (--skip-review flag)[/yellow]")
            reviewed_notes = classified_notes
        else:
            console.print(f"\n[bold]Step 4: Human review[/bold]")

            reviewer = Reviewer()
            reviewed_notes = await reviewer.review_notes(classified_notes)
            state = state.model_copy(update={"reviewed_notes": reviewed_notes})

            reviewer.print_summary(reviewed_notes)

        # Optional: Translate notes
        if translate:
            languages = {"fr": "French", "es": "Spanish", "de": "German", "it": "Italian", "pt": "Portuguese"}
            console.print(f"\n[bold]Step 4b: Translating to {languages[translate]}[/bold]")
            console.print("[dim]This may take a few minutes...[/dim]")

            tasks = [translate_text(note.title, note.description, translate, config) for note in reviewed_notes]
            translations = await asyncio.gather(*tasks)

            translated_notes = []
            for note, (title, desc) in zip(reviewed_notes, translations):
                translated_notes.append(note.model_copy(update={"title": title, "description": desc}))

            reviewed_notes = translated_notes
            console.print(f"[green]+ Translated {len(reviewed_notes)} notes[/green]")

        # Step 5: Publish markdown
        console.print(f"\n[bold]Step 5: Publishing release notes[/bold]")

        publisher = Publisher(output_dir)
        markdown_path = publisher.publish(reviewed_notes, workflow_config)
        json_path = publisher.generate_json_export(reviewed_notes)

        console.print(f"[green]+ Markdown saved to: {markdown_path}[/green]")
        console.print(f"[green]+ JSON saved to: {json_path}[/green]")

        # Optional: Generate MkDocs site
        if mkdocs:
            console.print(f"\n[bold]Step 6: Generating MkDocs site[/bold]")
            site_dir = publisher.publish_mkdocs(reviewed_notes, workflow_config)
            console.print(f"[green]+ MkDocs site generated: {site_dir}[/green]")
            console.print(f"[dim]To preview: mkdocs serve[/dim]")

        # Final summary
        console.print(f"\n[bold green]SUCCESS: Release notes generated successfully![/bold green]\n")

    except KeyboardInterrupt:
        console.print("\n\n[yellow]! Workflow interrupted by user[/yellow]")
        logger.warning("workflow_interrupted")

    except Exception as e:
        console.print(f"\n[bold red]ERROR: {e}[/bold red]")
        logger.error("workflow_failed", error=str(e), exc_info=True)
        raise


if __name__ == "__main__":
    main()

"""gitx CLI entry point."""

import click

from gitx import __version__
from gitx.commands.branch import branch as branch_cmd
from gitx.commands.branches import branches as branches_cmd
from gitx.commands.clean import clean as clean_cmd
from gitx.commands.commit_suggest import commit_suggest as commit_suggest_cmd
from gitx.commands.context import context as context_cmd
from gitx.commands.diff_summary import diff_summary as diff_summary_cmd
from gitx.commands.status import status as status_cmd

_BASE_HELP = "Base branch for comparisons (default: remote HEAD, then main/master)."


@click.group()
@click.version_option(version=__version__, prog_name="gitx")
def main() -> None:
    """gitx — machine-readable Git context for coding agents."""


@main.command()
def status() -> None:
    """Current repository state as JSON."""
    status_cmd()


@main.command()
@click.option("--base", default=None, help=_BASE_HELP)
def branches(base: str | None) -> None:
    """All local branches with divergence metadata."""
    branches_cmd(base=base)


@main.command()
@click.argument("name")
@click.option("--base", default=None, help=_BASE_HELP)
def branch(name: str, base: str | None) -> None:
    """Deep analysis of one branch (commits scoped to merge-base)."""
    branch_cmd(name, base=base)


@main.command("diff-summary")
def diff_summary() -> None:
    """Staged changes with line counts and rename tracking."""
    diff_summary_cmd()


@main.command("commit-suggest")
def commit_suggest() -> None:
    """Heuristic conventional-commit hints (not semantic analysis)."""
    commit_suggest_cmd()


@main.command()
@click.option("--older", type=int, default=30, show_default=True, help="Minimum branch age in days.")
@click.option("--base", default=None, help=_BASE_HELP)
@click.option("--execute", is_flag=True, help="Actually delete (default: dry run).")
@click.option("--exclude", multiple=True, help="Glob patterns to keep.")
def clean(older: int, base: str | None, execute: bool, exclude: tuple) -> None:
    """Find and optionally delete old merged branches."""
    clean_cmd(older=older, execute=execute, base=base, exclude=list(exclude))


@main.command()
@click.option("--base", default=None, help=_BASE_HELP)
def context(base: str | None) -> None:
    """One call, the whole picture — repository state for agents."""
    context_cmd(base=base)


if __name__ == "__main__":
    main()

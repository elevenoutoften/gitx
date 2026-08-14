"""gitx branch — deep analysis of a single branch.

All branch-specific metrics are computed over the range
``merge-base(base, branch)..branch`` so they describe only the commits
that belong to the branch — never inherited history.
"""

import json

from gitx import git
from gitx.commands.branches import age_days
from gitx.commands.errors import fail, fail_git


def get_branch_details(name: str, base: str | None = None) -> dict:
    """Assemble the single-branch document.

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()
    if not git.branch_exists(name):
        fail("BRANCH_NOT_FOUND", f"local branch '{name}' does not exist")

    resolved_base = git.default_branch(base)
    if resolved_base is None or not git.branch_exists(resolved_base):
        fail(
            "BASE_BRANCH_NOT_FOUND",
            "could not resolve base branch; pass --base explicitly",
        )

    current, _ = git.current_branch()
    is_base = name == resolved_base
    mb_full = None if is_base else git.merge_base(resolved_base, name)
    range_spec = f"{mb_full}..{name}" if mb_full else ""

    unique_commits = git.commits_in_range(range_spec) if range_spec else []
    touched_out = git.run(["diff", "--name-only", range_spec], allow_failure=True) if range_spec else None
    touched = sorted(touched_out.splitlines()) if touched_out else []

    ahead, behind = None, None
    upstream = git.upstream_of(name)
    comparison = upstream or (None if is_base else resolved_base)
    if comparison:
        counts = git.divergence(comparison, name)
        if counts:
            ahead, behind = counts

    last_commit = git.commit_info(name)

    return {
        "name": name,
        "is_current": name == current,
        "is_base": is_base,
        "is_merged": is_base or name in git.merged_branches(resolved_base),
        "base": resolved_base,
        "merge_base": mb_full[:7] if mb_full else None,
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "commit_count": len(unique_commits),
        "unique_commits": unique_commits,
        "authors": sorted({c["author"] for c in unique_commits}),
        "first_commit": unique_commits[0] if unique_commits else None,
        "last_commit": last_commit,
        "age_days": age_days(last_commit["date"]) if last_commit else 0,
        "touched_paths": touched,
    }


def branch(name: str, base: str | None = None) -> None:
    """Print single-branch analysis as JSON."""
    try:
        result = get_branch_details(name, base)
    except git.GitError as err:
        fail_git(err)
    print(json.dumps(result, indent=2))

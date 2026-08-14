"""gitx branches — overview of all local branches."""

import json
from datetime import datetime, timezone

from gitx import git
from gitx.commands.errors import fail, fail_git


def age_days(date_str: str) -> int:
    """Days since an ISO-8601 commit date."""
    commit_date = datetime.fromisoformat(date_str)
    return (datetime.now(timezone.utc) - commit_date).days


def analyze_branch(name: str, current: str, base: str, merged: set[str]) -> dict:
    """Build the branch overview entry.

    Semantics:
        ahead/behind: vs upstream when one is configured, otherwise vs
        the resolved base branch. None when neither is available.
        is_merged: merged into the base branch, or is the base itself.
        merge_base: merge-base of the branch with the base branch.
    """
    is_current = name == current
    is_base = name == base
    is_merged = is_base or name in merged

    last_commit = git.commit_info(name)
    age = age_days(last_commit["date"]) if last_commit else 0

    ahead, behind = None, None
    comparison = None
    upstream = git.upstream_of(name)
    if upstream:
        comparison = upstream
    elif not is_base:
        comparison = base
    if comparison:
        counts = git.divergence(comparison, name)
        if counts:
            ahead, behind = counts

    mb = None if is_base else git.merge_base(base, name)
    if mb:
        mb = mb[:7]

    touched = git.run(
        ["diff", "--name-only", f"{mb}..{name}"] if mb else ["diff", "--name-only", f"{base}...{name}"],
        allow_failure=True,
    )
    touched_count = len(touched.splitlines()) if touched else 0

    return {
        "name": name,
        "is_current": is_current,
        "is_base": is_base,
        "is_merged": is_merged,
        "base": base,
        "merge_base": mb,
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "age_days": age,
        "last_commit": last_commit,
        "touched_paths_count": touched_count,
    }


def get_branches(base: str | None = None) -> dict:
    """Assemble the branches document.

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()
    resolved_base = git.default_branch(base)
    if resolved_base is None or not git.branch_exists(resolved_base):
        fail(
            "BASE_BRANCH_NOT_FOUND",
            f"could not resolve base branch (tried: explicit arg, remote HEAD, "
            f"main, master); pass --base explicitly",
        )
    current, _ = git.current_branch()
    merged = git.merged_branches(resolved_base)
    branches = [analyze_branch(b, current, resolved_base, merged) for b in git.branch_list()]
    return {"base": resolved_base, "branches": branches, "total": len(branches)}


def branches(base: str | None = None) -> None:
    """Print branch overview as JSON."""
    try:
        result = get_branches(base)
    except git.GitError as err:
        fail_git(err)
    print(json.dumps(result, indent=2))

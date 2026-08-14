"""gitx clean — find (and optionally delete) old merged branches."""

import fnmatch
import json

from gitx import git
from gitx.commands.branches import age_days
from gitx.commands.errors import fail, fail_git

PROTECTED = {"main", "master", "develop", "trunk", "production"}


def find_cleanable(
    older: int,
    base: str | None = None,
    exclude: list[str] | None = None,
) -> dict:
    """Assemble the clean document (dry-run analysis).

    A branch is cleanable when it is: not protected, not current, not
    the base, merged into the base, older than ``older`` days, and not
    matching an exclude pattern.

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()
    resolved_base = git.default_branch(base)
    if resolved_base is None or not git.branch_exists(resolved_base):
        fail("BASE_BRANCH_NOT_FOUND", "could not resolve base branch; pass --base explicitly")

    current, _ = git.current_branch()
    merged = git.merged_branches(resolved_base)
    patterns = exclude or []

    cleanable: list[dict] = []
    for name in git.branch_list():
        if name == resolved_base or name in PROTECTED or name == current:
            continue
        if name not in merged:
            continue
        if any(fnmatch.fnmatch(name, p) for p in patterns):
            continue
        last = git.commit_info(name)
        age = age_days(last["date"]) if last else 0
        if age < older:
            continue
        cleanable.append({
            "name": name,
            "age_days": age,
            "last_commit_date": last["date"][:10] if last else None,
        })

    return {"base": resolved_base, "older_days": older, "branches": cleanable, "count": len(cleanable)}


def clean(older: int, execute: bool, base: str | None, exclude: list[str]) -> None:
    """Print cleanable branches; with --execute, delete them.

    Deletion uses ``git branch -d`` (safe: refuses unmerged branches).
    """
    try:
        result = find_cleanable(older, base, exclude)
    except git.GitError as err:
        fail_git(err)

    if execute:
        deleted, failed = [], []
        for b in result["branches"]:
            out = git.run(["branch", "-d", b["name"]], allow_failure=True)
            (deleted if out is not None else failed).append(b["name"])
        result["deleted"] = deleted
        result["delete_failed"] = failed

    result["dry_run"] = not execute
    print(json.dumps(result, indent=2))

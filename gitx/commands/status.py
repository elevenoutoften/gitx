"""gitx status — current repository state as JSON."""

import json

from gitx import git
from gitx.commands.errors import fail_git


def get_status() -> dict:
    """Assemble the status document.

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()
    branch, is_detached = git.current_branch()
    head = git.head_commit()
    tree = git.working_tree()
    last_commit = git.commit_info("HEAD")

    ahead, behind = None, None
    upstream = git.upstream_of(branch) if branch else None
    if upstream:
        counts = git.divergence(upstream, "HEAD")
        if counts:
            ahead, behind = counts

    return {
        "branch": branch,
        "is_detached": is_detached,
        "is_unborn": head is None,
        "head": head,
        "is_clean": (
            not tree["staged"] and not tree["unstaged"]
            and tree["untracked"] == 0 and not tree["conflicts"]
        ),
        "staged": len(tree["staged"]),
        "unstaged": len(tree["unstaged"]),
        "untracked": tree["untracked"],
        "conflicts": tree["conflicts"],
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "last_commit": last_commit,
    }


def status() -> None:
    """Print repository status as JSON."""
    try:
        result = get_status()
    except git.GitError as err:
        fail_git(err)
    print(json.dumps(result, indent=2))

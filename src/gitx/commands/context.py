"""gitx context — one call, the whole picture.

The flagship command. Returns everything a coding agent needs to
understand repository state in a single deterministic JSON document,
replacing the usual multi-command ritual:

    git status / git diff --stat / git branch -vv / git log /
    git rev-list --left-right / git merge-base / git diff --name-status

No inference, no guessing — only facts git itself reports, structured.
"""

import json

from gitx import git
from gitx.commands.branches import analyze_branch
from gitx.commands.errors import fail_git


def get_context(base: str | None = None) -> dict:
    """Assemble the full context document.

    Sections:
        repository: path + remotes
        head: branch, detachment, commit, unborn state
        working_tree: staged/unstaged/untracked/conflicts with files
        branch: divergence vs base, merge-base, unique commits
        changes: staged file detail with line counts
        base: resolved base branch and its last commit
        recent_commits: last 10 commits on HEAD

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()

    toplevel = git.run(["rev-parse", "--show-toplevel"], allow_failure=True)
    remotes_out = git.run(["remote", "-v"], allow_failure=True) or ""
    remotes: dict[str, str] = {}
    for line in remotes_out.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            remotes[parts[0]] = parts[1]

    branch, is_detached = git.current_branch()
    head_sha = git.head_commit()
    tree = git.working_tree()

    resolved_base = git.default_branch(base)
    base_valid = resolved_base is not None and git.branch_exists(resolved_base)

    # Branch section: divergence vs base (or upstream when set)
    branch_section: dict = {
        "name": branch,
        "base": resolved_base if base_valid else None,
        "upstream": git.upstream_of(branch) if branch else None,
        "ahead": None,
        "behind": None,
        "merge_base": None,
        "unique_commits": [],
    }
    if head_sha and branch and base_valid and branch != resolved_base:
        mb = git.merge_base(resolved_base, branch)
        branch_section["merge_base"] = mb[:7] if mb else None
        upstream = branch_section["upstream"]
        comparison = upstream or resolved_base
        counts = git.divergence(comparison, branch)
        if counts:
            branch_section["ahead"], branch_section["behind"] = counts
        if mb:
            branch_section["unique_commits"] = git.commits_in_range(f"{mb}..{branch}")

    staged_files = git.changed_files(staged=True)
    recent = git.recent_commits(10) if head_sha else []

    return {
        "repository": {
            "path": toplevel,
            "remotes": remotes,
        },
        "head": {
            "sha": head_sha,
            "branch": branch,
            "is_detached": is_detached,
            "is_unborn": head_sha is None,
            "commit": git.commit_info("HEAD"),
        },
        "base": {
            "branch": resolved_base if base_valid else None,
            "commit": git.commit_info(resolved_base) if base_valid else None,
        },
        "working_tree": {
            "clean": (
                not tree["staged"] and not tree["unstaged"]
                and tree["untracked"] == 0 and not tree["conflicts"]
            ),
            "staged": tree["staged"],
            "unstaged": tree["unstaged"],
            "untracked": tree["untracked"],
            "conflicts": tree["conflicts"],
        },
        "branch": branch_section,
        "changes": {
            "files": staged_files,
            "insertions": sum(f.get("insertions", 0) for f in staged_files),
            "deletions": sum(f.get("deletions", 0) for f in staged_files),
            "renames": [f for f in staged_files if f["status"] in ("renamed", "copied")],
        },
        "recent_commits": recent,
    }


def context(base: str | None = None) -> None:
    """Print the full context document as JSON."""
    try:
        result = get_context(base)
    except git.GitError as err:
        fail_git(err)
    print(json.dumps(result, indent=2))

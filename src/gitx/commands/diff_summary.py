"""gitx diff-summary — staged changes as structured JSON."""

import json

from gitx import git
from gitx.commands.errors import fail_git


def file_types(files: list[dict]) -> dict[str, int]:
    """Count files by extension ('' for extensionless paths)."""
    counts: dict[str, int] = {}
    for f in files:
        path = f["path"]
        ext = "." + path.rsplit(".", 1)[1] if "." in path.rsplit("/", 1)[-1] else ""
        counts[ext] = counts.get(ext, 0) + 1
    return counts


def estimate_scope(files: list[dict]) -> str:
    """Classify change size: empty, tiny, small, medium, large.

    - empty:  no files
    - tiny:   < 10 lines changed and <= 1 file
    - small:  10-49 lines or 2-3 files
    - medium: 50-200 lines or 4-8 files
    - large:  > 200 lines or > 8 files
    """
    if not files:
        return "empty"
    total_lines = sum(f.get("insertions", 0) + f.get("deletions", 0) for f in files)
    n = len(files)
    if total_lines > 200 or n > 8:
        return "large"
    if 50 <= total_lines <= 200 or 4 <= n <= 8:
        return "medium"
    if 10 <= total_lines < 50 or 2 <= n <= 3:
        return "small"
    return "tiny"


def get_diff_summary() -> dict:
    """Assemble the diff-summary document.

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()
    files = git.changed_files(staged=True)
    return {
        "files": files,
        "total_files": len(files),
        "total_insertions": sum(f.get("insertions", 0) for f in files),
        "total_deletions": sum(f.get("deletions", 0) for f in files),
        "file_types": file_types(files),
        "renames": [f for f in files if f["status"] in ("renamed", "copied")],
        "estimated_scope": estimate_scope(files),
    }


def diff_summary() -> None:
    """Print staged-changes summary as JSON."""
    try:
        result = get_diff_summary()
    except git.GitError as err:
        fail_git(err)
    print(json.dumps(result, indent=2))

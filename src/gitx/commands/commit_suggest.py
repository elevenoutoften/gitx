"""gitx commit-suggest — cheap heuristic commit-message hints.

EXPLICIT NON-GOAL: this command does not understand software intent.
It maps deterministic change shapes to conventional-commit vocabulary
and says so in its output. Semantic reasoning about what a change
*means* belongs to the LLM consuming gitx — gitx supplies facts.

Output carries ``"heuristic": true`` and per-hint notes describing the
rule that fired, so no consumer mistakes these for analysis.
"""

import json
import re

from gitx import git
from gitx.commands.errors import fail_git

_SCOPE_DIRS = ("src", "lib", "app", "packages", "modules", "components")


def scope_from_path(path: str) -> str:
    """Best-effort conventional-commit scope from a file path."""
    parts = path.replace("\\", "/").split("/")
    for i, part in enumerate(parts[:-1]):
        if part.lower() in _SCOPE_DIRS and i + 1 < len(parts) - 1:
            return parts[i + 1].split(".")[0]
    if "test" in path.lower():
        m = re.search(r"test[_-]?([A-Za-z0-9_]+)", path)
        if m:
            return m.group(1)
    for part in parts[:-1]:
        if part and part.lower() not in ("src", "lib", "app", "tests", "test", "spec"):
            return part
    return ""


def _is_test_path(path: str) -> bool:
    """True when a path conventionally names a test file."""
    name = path.rsplit("/", 1)[-1].lower()
    return (
        name.startswith("test_") or name.startswith("test-")
        or name.endswith("_test.py") or "tests/" in path or "__tests__" in path
    )


def _is_doc_path(path: str) -> bool:
    """True when a path conventionally names documentation."""
    name = path.rsplit("/", 1)[-1].lower()
    return (
        name.endswith((".md", ".rst", ".txt"))
        or "docs/" in path or "doc/" in path or name.startswith("readme")
    )


def classify(statuses: set[str], paths: list[str], diff: str) -> tuple[str, str]:
    """Map change shape to a conventional type.

    Returns:
        (type, note) where note names the rule that fired.
    """
    if statuses == {"added"}:
        if all(_is_test_path(p) for p in paths):
            return "test", "all added files are tests"
        if all(_is_doc_path(p) for p in paths):
            return "docs", "all added files are documentation"
        return "feat", "only new files"
    if all(_is_test_path(p) for p in paths):
        return "test", "all files are tests"
    if all(_is_doc_path(p) for p in paths):
        return "docs", "all files are documentation"
    if statuses == {"deleted"}:
        return "chore", "only deletions"
    if statuses == {"renamed"} or statuses <= {"renamed", "copied"}:
        return "refactor", "only renames/copies"
    diff_lower = diff.lower()
    if any(kw in diff_lower for kw in ("fix", "bug", "error", "issue", "crash")):
        return "fix", "diff mentions fix/bug/error keywords"
    added_defs = re.findall(r"^\+.*(?:def |class |function |func )\w+", diff, re.MULTILINE)
    if added_defs:
        return "feat", "adds new functions/classes"
    return "chore", "modification without strong signal"


def suggest(diff: str | None = None) -> dict:
    """Assemble the suggestion document for currently staged changes.

    One suggestion per staged change-set — a commit is one intent, not
    one file.

    Raises:
        GitError: NOT_GIT_REPOSITORY outside a repository.
    """
    git.require_repository()
    files = git.changed_files(staged=True)
    if not files:
        return {
            "heuristic": True,
            "suggestions": [],
            "note": "no staged changes; stage changes with git add first",
        }

    paths = [f["path"] for f in files]
    statuses = {f["status"] for f in files}
    diff_text = diff if diff is not None else (
        git.run(["diff", "--cached", "-U0"], allow_failure=True) or ""
    )

    ctype, note = classify(statuses, paths, diff_text)

    scopes = sorted({s for s in (scope_from_path(p) for p in paths) if s})
    scope = scopes[0] if len(scopes) == 1 else (scopes[0] if scopes else "")
    subject = (
        f"add {scope or paths[0].split('/')[-1].rsplit('.', 1)[0].replace('_', ' ')}"
        if statuses == {"added"}
        else f"update {len(paths)} file{'s' if len(paths) != 1 else ''}"
    )

    full = f"{ctype}({scope}): {subject}" if scope else f"{ctype}: {subject}"

    return {
        "heuristic": True,
        "suggestions": [{
            "type": ctype,
            "scope": scope,
            "subject": subject,
            "full": full,
            "rule": note,
            "files_considered": len(paths),
        }],
        "note": "rule-based hints only — not semantic analysis; verify before committing",
    }


def commit_suggest() -> None:
    """Print heuristic commit hints as JSON."""
    try:
        result = suggest()
    except git.GitError as err:
        fail_git(err)
    print(json.dumps(result, indent=2))

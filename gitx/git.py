"""Core git interaction layer.

Every git invocation in gitx goes through this module. It defines:

- GitError: typed failure with a stable machine-readable code
- run(): subprocess execution with explicit error classification
- Parsing primitives: divergence, merge-base, branch lists, changed files

Design rules:
- ``None`` in output schemas means *data unavailable* (no upstream,
  unborn repo, unresolvable ref). ``0`` means *measured zero*.
- Field separators in git log formats use \\x1f (unit separator) so
  commit messages containing pipes cannot corrupt parsing.
"""

import subprocess

US = "\x1f"  # unit separator for log formats
LOG_FMT = f"%H{US}%s{US}%an{US}%aI"


class GitError(Exception):
    """A git invocation failed in a classifiable way.

    Attributes:
        code: Stable machine-readable identifier (e.g. NOT_GIT_REPOSITORY).
        message: Human-readable detail.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def run(args: list[str], allow_failure: bool = False) -> str | None:
    """Run a git command and return stripped stdout.

    Args:
        args: Arguments after ``git`` (e.g. ``["rev-parse", "HEAD"]``).
        allow_failure: If True, return None on failure instead of raising.

    Returns:
        Stripped stdout, or None when the command failed and allow_failure
        is True.

    Raises:
        GitError: GIT_COMMAND_FAILED on failure when allow_failure is False.
    """
    result = subprocess.run(["git"] + args, capture_output=True, text=True)
    if result.returncode != 0:
        if allow_failure:
            return None
        raise GitError(
            "GIT_COMMAND_FAILED",
            "git " + " ".join(args) + ": " + result.stderr.strip(),
        )
    return result.stdout.rstrip()


def require_repository() -> None:
    """Verify the working directory is inside a git repository.

    Raises:
        GitError: NOT_GIT_REPOSITORY if not inside a repository.
    """
    out = run(["rev-parse", "--is-inside-work-tree"], allow_failure=True)
    if out != "true":
        raise GitError("NOT_GIT_REPOSITORY", "not inside a git work tree")


def is_inside_work_tree() -> bool:
    """Return True if the working directory is inside a git repository."""
    return run(["rev-parse", "--is-inside-work-tree"], allow_failure=True) == "true"


def head_commit() -> str | None:
    """Return the full SHA of HEAD, or None for an unborn repository."""
    return run(["rev-parse", "--verify", "--quiet", "HEAD"], allow_failure=True)


def current_branch() -> tuple[str | None, bool]:
    """Return (branch_name, is_detached).

    Returns:
        ("name", False) on a branch, (None, True) when detached,
        (None, False) on an unborn repository (HEAD points nowhere yet).
    """
    if head_commit() is None:
        return None, False
    out = run(["symbolic-ref", "--quiet", "--short", "HEAD"], allow_failure=True)
    if out is None:
        return None, True
    return out, False


def merge_base(base: str, branch: str) -> str | None:
    """Return the merge-base of two refs, or None if none exists."""
    return run(["merge-base", base, branch], allow_failure=True)


def divergence(base: str, head: str) -> tuple[int, int] | None:
    """Count commits unique to each side of two refs.

    Args:
        base: The reference point (upstream, base branch, ...).
        head: The local reference (branch, HEAD, ...).

    Returns:
        (ahead, behind) — commits reachable from head but not base, and
        from base but not head. None if either ref cannot be resolved.
    """
    out = run(["rev-list", "--left-right", "--count", f"{base}...{head}"], allow_failure=True)
    if not out:
        return None
    parts = out.split()
    if len(parts) != 2:
        return None
    behind, ahead = int(parts[0]), int(parts[1])
    return ahead, behind


def branch_list() -> list[str]:
    """Return all local branch names, sorted by name."""
    out = run(["branch", "--list", "--format=%(refname:short)"], allow_failure=True)
    if not out:
        return []
    return sorted(out.splitlines())


def branch_exists(name: str) -> bool:
    """Return True if a local branch with this name exists."""
    return (
        run(["show-ref", "--verify", "--quiet", f"refs/heads/{name}"], allow_failure=True)
        is not None
    )


def upstream_of(branch: str) -> str | None:
    """Return the upstream ref of a branch (e.g. 'origin/main'), or None."""
    return run(["rev-parse", "--abbrev-ref", f"{branch}@{{upstream}}"], allow_failure=True)


def merged_branches(base: str) -> set[str]:
    """Return the set of local branches merged into base."""
    out = run(["branch", "--merged", base], allow_failure=True)
    if not out:
        return set()
    return {line.lstrip("* ") for line in out.splitlines() if line.strip()}


def remote_head_branch() -> str | None:
    """Return the default branch name of the origin remote (e.g. 'main').

    Reads ``refs/remotes/origin/HEAD``; no network access required.
    Falls back to the sole remote if it is not named origin.
    """
    out = run(["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"], allow_failure=True)
    if out is None:
        remotes = run(["remote"], allow_failure=True)
        if remotes and len(remotes.splitlines()) == 1:
            remote = remotes.splitlines()[0]
            out = run(
                ["symbolic-ref", "--quiet", "--short", f"refs/remotes/{remote}/HEAD"],
                allow_failure=True,
            )
    if out is None:
        return None
    return out.split("/", 1)[1] if "/" in out else out


def default_branch(explicit: str | None = None) -> str | None:
    """Resolve the base branch for comparisons.

    Resolution order:
        1. explicit --base argument (returned as-is)
        2. remote default branch (origin/HEAD), if it exists locally
        3. a local branch named main or master
        4. None (caller decides how to report the gap)

    Args:
        explicit: User-supplied base, returned as-is if given.

    Returns:
        A local branch name, or None if nothing could be resolved.
    """
    if explicit:
        return explicit
    remote = remote_head_branch()
    if remote and branch_exists(remote):
        return remote
    for candidate in ("main", "master"):
        if branch_exists(candidate):
            return candidate
    return None


def changed_files(staged: bool) -> list[dict]:
    """Parse staged (or unstaged) changes into structured file entries.

    Uses ``-z`` NUL-separated output so filenames with spaces, unicode,
    or quotes are handled exactly. Rename/copy scores (R100, C087, ...)
    are parsed; entries always carry a ``status`` key.

    Args:
        staged: True for the index (``--cached``), False for the worktree.

    Returns:
        List of dicts: path, status (added|modified|deleted|renamed|
        copied|type_changed|unmerged), insertions, deletions, and
        old_path for renames/copies.
    """
    diff_args = ["diff"] + (["--cached"] if staged else [])
    name_status = run(diff_args + ["--name-status", "-z"], allow_failure=True)
    numstat = run(diff_args + ["--numstat", "-z"], allow_failure=True)

    # numstat -z: "ins\tdels\tpath\0" per file; for renames the entry is
    # "ins\tdels\0old\0new" — split on \0 first, then reassemble.
    stats: dict[str, dict] = {}
    if numstat:
        tokens = numstat.split("\0")
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if not token:
                i += 1
                continue
            parts = token.split("\t")
            if len(parts) == 3:
                ins, dels, path = parts
                if path == "" and i + 2 < len(tokens):
                    # rename: next two tokens are old and new paths
                    new_path = tokens[i + 2]
                    i += 3
                else:
                    new_path = path
                    i += 1
                stats[new_path] = {
                    "insertions": int(ins) if ins.isdigit() else 0,
                    "deletions": int(dels) if dels.isdigit() else 0,
                }
            else:
                i += 1

    status_map = {
        "A": "added", "M": "modified", "D": "deleted", "R": "renamed",
        "C": "copied", "T": "type_changed", "U": "unmerged",
    }
    files: list[dict] = []
    if name_status:
        # name-status -z layout: STATUS\0path[\0path2]\0 ... where the
        # status code (M, A, R100, C087, ...) is its own NUL-separated
        # token, never combined with the path.
        tokens = name_status.split("\0")
        i = 0
        while i < len(tokens):
            code = tokens[i]
            if not code:
                i += 1
                continue
            letter = code[0]
            if letter in ("R", "C") and i + 2 < len(tokens):
                old_path, new_path = tokens[i + 1], tokens[i + 2]
                i += 3
            elif i + 1 < len(tokens):
                old_path, new_path = None, tokens[i + 1]
                i += 2
            else:
                break

            entry: dict = {"path": new_path, "status": status_map.get(letter, "modified")}
            if old_path is not None:
                entry["old_path"] = old_path
            stat = stats.get(new_path)
            if stat:
                entry["insertions"] = stat["insertions"]
                entry["deletions"] = stat["deletions"]
            files.append(entry)

    return files


# Unmerged porcelain XY codes (all conflict variants)
_UNMERGED_XY = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}


def working_tree() -> dict:
    """Return working-tree state: staged, unstaged, untracked, conflicts.

    Returns:
        Dict with staged/unstaged file lists, untracked count, and a
        conflicts list (paths in unmerged state).
    """
    out = run(["status", "--porcelain", "-z"], allow_failure=True) or ""
    staged: list[dict] = []
    unstaged: list[dict] = []
    conflicts: list[str] = []
    untracked = 0

    status_map = {
        "A": "added", "M": "modified", "D": "deleted",
        "R": "renamed", "C": "copied", "T": "type_changed",
    }

    tokens = out.split("\0")
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if len(token) < 3:
            i += 1
            continue
        x, y, path = token[0], token[1], token[3:]
        rename_source = None
        if x in ("R", "C") and i + 1 < len(tokens):
            rename_source = tokens[i + 1]
            i += 1
        i += 1

        if x == "?" and y == "?":
            untracked += 1
            continue

        xy = x + y
        if xy in _UNMERGED_XY:
            conflicts.append(path)
            continue

        if x not in (" ", "?"):
            entry: dict = {"path": path, "status": status_map.get(x, "modified")}
            if rename_source is not None:
                entry["old_path"] = rename_source
            staged.append(entry)
        if y not in (" ", "?"):
            unstaged.append({"path": path, "status": status_map.get(y, "modified")})

    return {
        "staged": staged,
        "unstaged": unstaged,
        "untracked": untracked,
        "conflicts": conflicts,
    }


def commit_info(ref: str) -> dict | None:
    """Return commit metadata for a ref, or None if unresolvable.

    Returns:
        Dict with hash (7 chars), message, author, date — or None.
    """
    out = run(["log", "-1", f"--format={LOG_FMT}", ref], allow_failure=True)
    return _parse_commit_line(out)


def commits_in_range(range_spec: str) -> list[dict]:
    """Return commit info for every commit in a revision range, oldest first.

    Args:
        range_spec: e.g. "main..feature" or "abc123..HEAD".

    Returns:
        List of commit dicts, oldest first. Empty if range is invalid.
    """
    out = run(["log", "--reverse", f"--format={LOG_FMT}", range_spec], allow_failure=True)
    if not out:
        return []
    commits = []
    for line in out.splitlines():
        info = _parse_commit_line(line)
        if info:
            commits.append(info)
    return commits


def recent_commits(n: int = 10) -> list[dict]:
    """Return the last n commits on HEAD, oldest first.

    Safe on young or shallow repositories (no HEAD~n assumptions).
    """
    out = run(["log", "--reverse", f"--max-count={n}", f"--format={LOG_FMT}", "HEAD"], allow_failure=True)
    if not out:
        return []
    return [c for c in (_parse_commit_line(line) for line in out.splitlines()) if c]


def _parse_commit_line(line: str | None) -> dict | None:
    """Parse one LOG_FMT-formatted line into a commit dict."""
    if not line:
        return None
    parts = line.split(US)
    if len(parts) != 4:
        return None
    return {
        "hash": parts[0][:7],
        "message": parts[1],
        "author": parts[2],
        "date": parts[3],
    }

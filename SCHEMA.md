# gitx output schema (v0.2)

Every command prints a single JSON document to stdout and exits:

- `0` on success
- `1` on any failure, with the uniform error envelope:

```json
{"ok": false, "error": {"code": "<CODE>", "message": "<human detail>"}}
```

| code | meaning |
|---|---|
| `NOT_GIT_REPOSITORY` | cwd is not inside a git repository |
| `BRANCH_NOT_FOUND` | the requested branch does not exist |
| `BASE_BRANCH_NOT_FOUND` | base resolution failed and no `--base` given |
| `GIT_COMMAND_FAILED` | an underlying git invocation failed unexpectedly |
| `GIT_NOT_FOUND` | git is not on PATH |

## Shared field types

### `commit` object

```json
{"hash": "8f2ab1c", "message": "Add login flow", "author": "Nyx", "date": "2026-08-10T09:12:00+07:00"}
```

`hash` is the 7-char short SHA everywhere (including `merge_base`).

### `file` object (diff-summary / staged entries)

```json
{
  "path": "src/auth.py",
  "old_path": "src/login.py",   // renamed/copied only
  "status": "added|modified|deleted|renamed|copied",
  "insertions": 12,
  "deletions": 3
}
```

Binary files carry `insertions: 0, deletions: 0` (git reports `-` for
those; gitx normalizes to zero rather than inventing numbers).

## `gitx status`

```json
{
  "branch": "main",            // null when detached or unborn
  "head": "8f2ab1c…",          // full SHA; null when unborn
  "is_detached": false,
  "is_unborn": false,
  "is_clean": true,            // true iff nothing staged, unstaged, untracked, or conflicting
  "staged": 0,                 // file counts
  "unstaged": 0,
  "untracked": 0,
  "conflicts": [],             // file paths, empty outside a merge/rebase conflict
  "upstream": "origin/main",   // null when none configured
  "ahead": 1,                  // vs upstream; null when no upstream
  "behind": 2,
  "last_commit": { "commit" }  // null when unborn
}
```

`ahead` counts commits in `upstream..HEAD`, `behind` counts
`HEAD..upstream` — verified direction, not a guess.

## `gitx branches`

```json
{
  "base": "main",
  "total": 3,
  "branches": [
    {
      "name": "feature/auth",
      "is_current": false,
      "is_base": false,
      "is_merged": false,       // merged into base, or is the base
      "base": "main",
      "upstream": null,
      "ahead": 2,               // vs upstream if set, else vs base; null otherwise
      "behind": 1,
      "merge_base": "4d91e02",  // vs base; null for the base branch itself
      "touched_paths_count": 4, // paths changed in merge_base..branch
      "age_days": 12,
      "last_commit": { "commit" }
    }
  ]
}
```

## `gitx branch NAME`

All branch metrics are computed over `merge_base(base, NAME)..NAME`,
so they describe only the commits that belong to the branch — never
the entire repository history.

```json
{
  "name": "feature/auth",
  "is_current": true,
  "is_base": false,
  "is_merged": false,
  "base": "main",
  "merge_base": "4d91e02",     // null when NAME is the base itself
  "upstream": "origin/main",
  "ahead": 2,                  // vs upstream if set, else vs base
  "behind": 1,
  "commit_count": 2,           // unique commits only
  "unique_commits": [ { "commit" } ],  // oldest first
  "first_commit": { "commit" },  // oldest unique commit; null when 0
  "last_commit": { "commit" },   // tip of NAME (always present if repo has commits)
  "authors": ["Nyx"],
  "touched_paths": ["src/auth.py", "tests/test_auth.py"]
}
```

## `gitx diff-summary`

Staged changes only (`git diff --cached`), including rename/copy
detection with line-level statistics.

```json
{
  "files": [ { "file" } ],
  "total_files": 3,
  "total_insertions": 41,
  "total_deletions": 7,
  "renames": [ { "file" } ],     // subset of files where status is renamed/copied
  "file_types": {".py": 2, ".md": 1},
  "estimated_scope": "small"     // empty | small (<10 files) | medium (<50) | large
}
```

## `gitx commit-suggest`

```json
{
  "heuristic": true,
  "note": "rule-based hints only — not semantic analysis; verify before committing",
  "suggestions": [
    {
      "type": "test",
      "scope": "tests",
      "subject": "add tests",
      "full": "test(tests): add tests",
      "rule": "all added files are tests",
      "files_considered": 2
    }
  ]
}
```

`suggestions` is empty with a `no staged changes` note when nothing is
staged. At most one suggestion — one commit, one intent. Types:
`feat`, `fix`, `refactor`, `test`, `docs`, `chore`.

## `gitx clean`

```json
{
  "dry_run": true,               // false only with --execute
  "base": "main",
  "older_than_days": 30,
  "count": 1,
  "branches": [
    {"name": "feature/old", "merged_at": "4d91e02", "age_days": 45}
  ],
  "deleted": []                  // populated when --execute
}
```

Never touches the base branch, the current branch, or unmerged
branches. `--exclude` accepts shell globs.

## `gitx context`

Composition of the above; top-level keys are exactly:

```
repository, head, base, working_tree, branch, changes, recent_commits
```

See README for the full example. `changes.staged` uses the `file`
object type; `recent_commits` holds up to 10 commits, oldest first,
and is safe on shallow or young repositories.

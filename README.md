<p align="center">
  <img src="docs/logo.svg" alt="gitx" width="480">
</p>

<p align="center"><b>Machine-readable Git context for coding agents.</b><br>
One deterministic JSON document instead of a pile of <code>git status</code> output, porcelain parsing, and shell glue.</p>

<p align="center">
  <img alt="PyPI - Python Version" src="https://img.shields.io/badge/python-3.10%2B-blue">
  <img alt="Tests" src="https://github.com/elevenoutoften/gitx/actions/workflows/ci.yml/badge.svg">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
</p>

---

Coding agents need to *understand* a repository before touching it.
Usually that means running half a dozen git commands, parsing porcelain
output by hand, and hoping the edge cases (detached HEAD, unborn
repositories, mid-merge conflicts) don't bite.

**gitx** does that once, correctly, and prints structured JSON:

```bash
gitx context
```

## Install

```bash
pip install gitx
```

Requires `git >= 2.11` on `PATH`. Python 3.10+.

## The flagship: `gitx context`

One call returns everything an agent needs to orient itself:

```bash
$ gitx context
{
  "repository": {"path": "/work/myapp", "remotes": {"origin": "git@github.com:acme/myapp.git"}},
  "head": {"branch": "feature/auth", "sha": "8f2ab1c…", "is_detached": false, "is_unborn": false},
  "base": {"branch": "main", "commit": {"hash": "4d91e02", "message": "Release 0.9"}},
  "working_tree": {"clean": false, "staged": [{"status": "modified", "path": "auth.py", ...}], "conflicts": []},
  "branch": {"name": "feature/auth", "base": "main", "merge_base": "4d91e02",
             "ahead": 2, "behind": 1, "unique_commits": [...], "authors": ["Nyx"]},
  "recent_commits": [...]
}
```

Full field-by-field contract: **[docs/SCHEMA.md](docs/SCHEMA.md)**.

## The rest of the toolbox

| Command | What it answers |
|---|---|
| `gitx status` | Branch, head, clean/dirty, conflicts, divergence vs upstream |
| `gitx branches [--base B]` | Overview of all local branches vs the base branch |
| `gitx branch NAME [--base B]` | Deep dive into one branch: unique commits, authors, touched paths |
| `gitx diff-summary` | Staged changes with per-file status, renames, line counts |
| `gitx commit-suggest` | Cheap *heuristic* commit-type hints (see honesty note below) |
| `gitx clean [--execute]` | Find (and delete) old merged branches, dry-run by default |

Every command accepts `--help` and prints exactly one JSON document to
stdout — pipe-friendly by design.

### Base branch resolution

gitx never hardcodes `main`. Resolution order:

1. explicit `--base` flag
2. remote HEAD (`git symbolic-ref refs/remotes/origin/HEAD`)
3. local `main`, then `master`

### Errors are data

Every failure exits non-zero with a stable, documented envelope:

```json
{"ok": false, "error": {"code": "NOT_GIT_REPOSITORY", "message": "…"}}
```

No silent fallbacks, no `is_clean: true` for a directory that isn't a
repository. Codes: `NOT_GIT_REPOSITORY`, `BRANCH_NOT_FOUND`,
`BASE_BRANCH_NOT_FOUND`, `GIT_COMMAND_FAILED`, `GIT_NOT_FOUND`.

### `commit-suggest` is deliberately humble

It maps deterministic change shapes (only new files, all tests, all
docs, only deletions, renames) to conventional-commit vocabulary — and
says so in every response (`"heuristic": true`, rule disclosed).
Understanding intent is your LLM's job; gitx just feeds it facts.

## Development

```bash
git clone https://github.com/elevenoutoften/gitx && cd gitx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest          # 35 tests, all against real temporary git repositories
```

No git mocking anywhere. The test suite builds real repos — including
a diverged-topology fixture with exact known ahead/behind values,
a mid-merge conflict, an unborn repository, and unicode filenames.

## License

[MIT](LICENSE) © Nyx Prime

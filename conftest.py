"""Pytest fixtures: real temporary git repositories, exact known states.

No git mocking anywhere — every test runs real git and the real gitx
CLI as a subprocess, then asserts exact values. The topology fixture
builds the shape from the project plan:

              D---E feature
             /
    A---B---C---H main (local)
                 \\
                  F---G origin/main (fetched)
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

SRC = str(Path(__file__).parent.parent / "src")


def git(cwd: Path, *args: str, check: bool = True) -> str:
    """Run a git command in cwd, return stdout."""
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=check
    )
    return result.stdout.rstrip()


def gitx(cwd: Path, *args: str) -> tuple[int, dict]:
    """Run the gitx CLI, return (exit_code, parsed_stdout_json)."""
    result = subprocess.run(
        [sys.executable, "-m", "gitx.cli", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env={"PYTHONPATH": SRC, "PATH": "/usr/bin:/bin", "HOME": str(cwd)},
    )
    return result.returncode, json.loads(result.stdout)


def init_repo(path: Path, branch: str = "main") -> Path:
    """Init a repo with fixed identity and one commit helper available."""
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", branch)
    git(path, "config", "user.email", "test@example.com")
    git(path, "config", "user.name", "Test User")
    # Isolate from any host git config that could alter behaviour
    git(path, "config", "commit.gpgsign", "false")
    return path


def commit_file(repo: Path, name: str, content: str, message: str) -> str:
    """Write a file, commit it, return the new commit's SHA."""
    (repo / name).write_text(content)
    git(repo, "add", name)
    git(repo, "commit", "-qm", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Empty initialized repository, default branch main."""
    return init_repo(tmp_path / "repo")


@pytest.fixture
def repo_with_commit(repo: Path) -> Path:
    """Repository with one commit."""
    commit_file(repo, "README.md", "# Test\n", "Initial commit")
    return repo


@pytest.fixture
def topology(tmp_path: Path) -> dict:
    """The adversarial topology with exact known divergence values.

    Layout after fixture returns (local repo at tmp_path/local):
        main:    A B C H          (H is local-only)
        feature:     D E          (forked at C, no upstream)
        origin/main: A B C F G    (fetched)

    Exact values (base = local main):
        status on main:  ahead=1 behind=2  (vs origin/main)
        feature vs main: ahead=2 behind=1, merge-base=C
        feature unique commits: [D, E], files d_file.py, e_file.py
    """
    origin = tmp_path / "origin.git"
    subprocess.run(
        ["git", "init", "-q", "--bare", "-b", "main", str(origin)],
        check=True, capture_output=True,
    )

    local = init_repo(tmp_path / "local")
    git(local, "remote", "add", "origin", str(origin))

    shas = {}
    shas["A"] = commit_file(local, "a.txt", "a\n", "A")
    shas["B"] = commit_file(local, "b.txt", "b\n", "B")
    shas["C"] = commit_file(local, "c.txt", "c\n", "C")
    git(local, "push", "-q", "-u", "origin", "main")

    git(local, "checkout", "-qb", "feature")
    shas["D"] = commit_file(local, "d_file.py", "# d\n", "D")
    shas["E"] = commit_file(local, "e_file.py", "# e\n", "E")

    git(local, "checkout", "-q", "main")
    shas["H"] = commit_file(local, "h.txt", "h\n", "H")

    # Advance origin/main with F, G via a second clone
    other = init_repo(tmp_path / "other")
    git(other, "remote", "add", "origin", str(origin))
    git(other, "fetch", "-q", "origin")
    git(other, "checkout", "-q", "-b", "main", "origin/main")
    shas["F"] = commit_file(other, "f.txt", "f\n", "F")
    shas["G"] = commit_file(other, "g.txt", "g\n", "G")
    git(other, "push", "-q", "origin", "main")

    git(local, "fetch", "-q", "origin")

    return {"local": local, "shas": shas}


@pytest.fixture
def conflicted_repo(tmp_path: Path) -> Path:
    """Repository in a mid-merge conflict state on c.txt."""
    repo = init_repo(tmp_path / "conflict")
    (repo / "c.txt").write_text("common\noriginal\n")
    git(repo, "add", "c.txt")
    git(repo, "commit", "-qm", "init")
    git(repo, "checkout", "-qb", "feat")
    (repo / "c.txt").write_text("common\nfeat version\n")
    git(repo, "commit", "-qam", "feat side")
    git(repo, "checkout", "-q", "main")
    (repo / "c.txt").write_text("common\nmain version\n")
    git(repo, "commit", "-qam", "main side")
    result = subprocess.run(
        ["git", "merge", "-q", "feat"], cwd=repo, capture_output=True, text=True
    )
    assert result.returncode != 0, "expected merge conflict"
    return repo

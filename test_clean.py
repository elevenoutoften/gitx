"""gitx clean — old merged branch detection and deletion."""

import subprocess
import time
from datetime import datetime, timedelta, timezone

from conftest import commit_file, git, gitx


def make_old_merged_branch(repo, name="feature/old"):
    """Create a merged branch whose tip commit is ~45 days old."""
    git(repo, "checkout", "-qb", name)
    commit_file(repo, "old.txt", "old\n", "old work")
    old_date = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    env = {"GIT_AUTHOR_DATE": old_date, "GIT_COMMITTER_DATE": old_date}
    subprocess.run(
        ["git", "commit", "--amend", "-qm", "old work", "--date", old_date],
        cwd=repo, capture_output=True, text=True, check=True,
        env={**subprocess.os.environ, **env},
    )
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", name, "-m", "merge old")
    return name


class TestClean:
    def test_dry_run_lists_old_merged(self, repo_with_commit):
        name = make_old_merged_branch(repo_with_commit)
        code, d = gitx(repo_with_commit, "clean", "--older", "30")
        assert code == 0
        assert d["dry_run"] is True
        assert d["count"] == 1
        assert d["branches"][0]["name"] == name
        assert d["branches"][0]["age_days"] >= 44

    def test_fresh_branches_excluded(self, repo_with_commit):
        git(repo_with_commit, "checkout", "-qb", "feature/fresh")
        commit_file(repo_with_commit, "fresh.txt", "f\n", "fresh work")
        git(repo_with_commit, "checkout", "-q", "main")
        git(repo_with_commit, "merge", "-q", "feature/fresh", "-m", "merge fresh")
        code, d = gitx(repo_with_commit, "clean", "--older", "30")
        assert code == 0
        assert d["count"] == 0

    def test_unmerged_branches_excluded(self, repo_with_commit):
        git(repo_with_commit, "checkout", "-qb", "feature/unmerged")
        commit_file(repo_with_commit, "u.txt", "u\n", "unmerged work")
        git(repo_with_commit, "checkout", "-q", "main")
        code, d = gitx(repo_with_commit, "clean", "--older", "0")
        assert code == 0
        assert all(b["name"] != "feature/unmerged" for b in d["branches"])

    def test_execute_deletes(self, repo_with_commit):
        name = make_old_merged_branch(repo_with_commit)
        code, d = gitx(repo_with_commit, "clean", "--older", "30", "--execute")
        assert code == 0
        assert d["dry_run"] is False
        assert d["deleted"] == [name]
        # Verify actually gone
        out = subprocess.run(
            ["git", "branch", "--list", name],
            cwd=repo_with_commit, capture_output=True, text=True,
        )
        assert out.stdout.strip() == ""

    def test_exclude_pattern(self, repo_with_commit):
        make_old_merged_branch(repo_with_commit, "keep/old")
        code, d = gitx(repo_with_commit, "clean", "--older", "30", "--exclude", "keep/*")
        assert code == 0
        assert d["count"] == 0

"""gitx status — exact assertions."""

from conftest import commit_file, git, gitx


class TestStatus:
    def test_clean_repo(self, repo_with_commit):
        code, d = gitx(repo_with_commit, "status")
        assert code == 0
        assert d["branch"] == "main"
        assert d["is_detached"] is False
        assert d["is_unborn"] is False
        assert d["is_clean"] is True
        assert d["staged"] == 0
        assert d["unstaged"] == 0
        assert d["untracked"] == 0
        assert d["conflicts"] == []
        assert d["upstream"] is None
        assert d["ahead"] is None
        assert d["behind"] is None
        assert d["last_commit"]["message"] == "Initial commit"

    def test_unborn_repo(self, repo):
        code, d = gitx(repo, "status")
        assert code == 0
        assert d["is_unborn"] is True
        assert d["is_detached"] is False
        assert d["branch"] is None
        assert d["head"] is None
        assert d["last_commit"] is None

    def test_detached_head(self, repo_with_commit):
        git(repo_with_commit, "checkout", "-q", "--detach")
        code, d = gitx(repo_with_commit, "status")
        assert code == 0
        assert d["is_detached"] is True
        assert d["branch"] is None
        assert d["head"] is not None

    def test_staged_unstaged_untracked_counts(self, repo_with_commit):
        (repo_with_commit / "new.txt").write_text("new\n")
        (repo_with_commit / "README.md").write_text("changed\n")
        git(repo_with_commit, "add", "new.txt")
        code, d = gitx(repo_with_commit, "status")
        assert code == 0
        assert d["staged"] == 1
        assert d["unstaged"] == 1
        assert d["untracked"] == 0
        assert d["is_clean"] is False

    def test_conflict_reported(self, conflicted_repo):
        code, d = gitx(conflicted_repo, "status")
        assert code == 0
        assert d["conflicts"] == ["c.txt"]
        assert d["is_clean"] is False

    def test_topology_ahead_behind_exact(self, topology):
        """Truth: main is 1 ahead (H), 2 behind (F, G) vs origin/main."""
        code, d = gitx(topology["local"], "status")
        assert code == 0
        assert d["upstream"] == "origin/main"
        assert d["ahead"] == 1
        assert d["behind"] == 2

    def test_unicode_filename_untracked(self, repo_with_commit):
        (repo_with_commit / "sp ace é.txt").write_text("x")
        code, d = gitx(repo_with_commit, "status")
        assert code == 0
        assert d["untracked"] == 1

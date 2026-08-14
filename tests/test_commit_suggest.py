"""gitx commit-suggest — heuristic hints, honestly labeled."""

from conftest import commit_file, git, gitx


class TestCommitSuggest:
    def test_no_staged_changes(self, repo_with_commit):
        code, d = gitx(repo_with_commit, "commit-suggest")
        assert code == 0
        assert d["heuristic"] is True
        assert d["suggestions"] == []
        assert "no staged changes" in d["note"]

    def test_always_labeled_heuristic(self, repo_with_commit):
        (repo_with_commit / "new_feature.py").write_text("x = 1\n")
        git(repo_with_commit, "add", "new_feature.py")
        code, d = gitx(repo_with_commit, "commit-suggest")
        assert code == 0
        assert d["heuristic"] is True
        assert d["note"].startswith("rule-based hints")
        assert len(d["suggestions"]) == 1
        s = d["suggestions"][0]
        assert s["type"] == "feat"
        assert s["rule"]  # rule that fired is disclosed
        assert "confidence" not in s  # no bogus scores

    def test_docs_detection(self, repo_with_commit):
        (repo_with_commit / "guide.md").write_text("# Guide\n")
        git(repo_with_commit, "add", "guide.md")
        code, d = gitx(repo_with_commit, "commit-suggest")
        assert d["suggestions"][0]["type"] == "docs"

    def test_test_detection(self, repo_with_commit):
        (repo_with_commit / "test_widget.py").write_text("def test_x():\n    pass\n")
        git(repo_with_commit, "add", "test_widget.py")
        code, d = gitx(repo_with_commit, "commit-suggest")
        assert d["suggestions"][0]["type"] == "test"

    def test_multi_file_single_suggestion(self, repo_with_commit):
        """One commit = one intent: multi-file staged set yields one hint."""
        commit_file(repo_with_commit, "auth.py", "token = 1\n", "auth")
        (repo_with_commit / "auth.py").write_text("token = 2\n")
        (repo_with_commit / "auth_test.py").write_text("def test_t():\n    pass\n")
        git(repo_with_commit, "add", "auth.py", "auth_test.py")
        code, d = gitx(repo_with_commit, "commit-suggest")
        assert code == 0
        assert len(d["suggestions"]) == 1
        assert d["suggestions"][0]["files_considered"] == 2

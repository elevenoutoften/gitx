"""gitx diff-summary — exact assertions including rename/copy/unicode."""

from conftest import git, gitx


class TestDiffSummary:
    def test_empty_when_nothing_staged(self, repo_with_commit):
        code, d = gitx(repo_with_commit, "diff-summary")
        assert code == 0
        assert d["files"] == []
        assert d["total_files"] == 0
        assert d["total_insertions"] == 0
        assert d["total_deletions"] == 0
        assert d["file_types"] == {}
        assert d["estimated_scope"] == "empty"

    def test_added_modified_deleted_exact(self, repo_with_commit):
        (repo_with_commit / "old.txt").write_text("to delete\n")
        git(repo_with_commit, "add", "old.txt")
        git(repo_with_commit, "commit", "-qm", "add old.txt")
        # Stage: modify README + delete old.txt + add new file
        (repo_with_commit / "README.md").write_text("# Test\nmore\n")
        (repo_with_commit / "new.py").write_text("x = 1\n")
        git(repo_with_commit, "add", "README.md", "new.py")
        git(repo_with_commit, "rm", "-q", "old.txt")
        code, d = gitx(repo_with_commit, "diff-summary")
        assert code == 0
        by_path = {f["path"]: f for f in d["files"]}
        assert set(by_path) == {"README.md", "new.py", "old.txt"}
        assert by_path["README.md"]["status"] == "modified"
        assert by_path["new.py"]["status"] == "added"
        assert by_path["old.txt"]["status"] == "deleted"
        assert by_path["old.txt"]["deletions"] == 1

    def test_rename_exact(self, repo_with_commit):
        git(repo_with_commit, "mv", "README.md", "INTRO.md")
        code, d = gitx(repo_with_commit, "diff-summary")
        assert code == 0
        assert len(d["files"]) == 1
        f = d["files"][0]
        assert f["status"] == "renamed"
        assert f["path"] == "INTRO.md"
        assert f["old_path"] == "README.md"
        assert "insertions" in f and "deletions" in f
        assert d["renames"] == [f]

    def test_unicode_and_space_filenames(self, repo_with_commit):
        name = "sp ace é.txt"
        (repo_with_commit / name).write_text("hello\n")
        git(repo_with_commit, "add", name)
        code, d = gitx(repo_with_commit, "diff-summary")
        assert code == 0
        assert [f["path"] for f in d["files"]] == [name]
        assert d["files"][0]["status"] == "added"
        assert d["files"][0]["insertions"] == 1

    def test_line_counts_exact(self, repo_with_commit):
        (repo_with_commit / "README.md").write_text("# Test\nline2\nline3\n")
        git(repo_with_commit, "add", "README.md")
        code, d = gitx(repo_with_commit, "diff-summary")
        assert code == 0
        assert d["total_insertions"] == 2
        assert d["total_deletions"] == 0
        assert d["total_files"] == 1
        assert d["file_types"] == {".md": 1}

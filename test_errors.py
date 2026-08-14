"""Error semantics — every command fails loudly and consistently."""

from pathlib import Path

from conftest import gitx


class TestErrorSemantics:
    def test_not_a_repository(self, tmp_path):
        code, d = gitx(tmp_path, "status")
        assert code == 1
        assert d["ok"] is False
        assert d["error"]["code"] == "NOT_GIT_REPOSITORY"

    def test_not_a_repository_all_commands(self, tmp_path):
        for cmd in (["status"], ["branches"], ["diff-summary"],
                    ["commit-suggest"], ["context"], ["clean"]):
            code, d = gitx(tmp_path, *cmd)
            assert code == 1, f"{cmd} should exit 1 outside a repo"
            assert d["ok"] is False
            assert d["error"]["code"] == "NOT_GIT_REPOSITORY"

    def test_branch_not_found(self, repo_with_commit):
        code, d = gitx(repo_with_commit, "branch", "does-not-exist")
        assert code == 1
        assert d["error"]["code"] == "BRANCH_NOT_FOUND"

    def test_base_branch_not_found(self, repo_with_commit):
        # Repo whose default branch is not main/master: resolution fails
        # unless --base is given. main exists here, so pass a bad base.
        code, d = gitx(repo_with_commit, "branches", "--base", "trunk")
        assert code == 1
        assert d["error"]["code"] == "BASE_BRANCH_NOT_FOUND"

    def test_error_envelope_shape(self, tmp_path):
        code, d = gitx(tmp_path, "status")
        assert set(d.keys()) == {"ok", "error"}
        assert set(d["error"].keys()) == {"code", "message"}

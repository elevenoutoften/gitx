"""gitx context — the flagship, exact assertions."""

from conftest import gitx


class TestContext:
    def test_topology_full_document(self, topology):
        local = topology["local"]
        shas = topology["shas"]
        code, d = gitx(local, "context", "--base", "main")
        assert code == 0

        assert set(d.keys()) == {
            "repository", "head", "base", "working_tree",
            "branch", "changes", "recent_commits",
        }

        # repository
        assert d["repository"]["path"] == str(local)
        assert "origin" in d["repository"]["remotes"]

        # head
        assert d["head"]["branch"] == "main"
        assert d["head"]["is_detached"] is False
        assert d["head"]["is_unborn"] is False
        assert d["head"]["sha"] == shas["H"]
        assert d["head"]["commit"]["message"] == "H"

        # base
        assert d["base"]["branch"] == "main"
        assert d["base"]["commit"]["hash"] == shas["H"][:7]

        # working tree is clean at fixture time
        assert d["working_tree"]["clean"] is True
        assert d["working_tree"]["staged"] == []
        assert d["working_tree"]["conflicts"] == []

        # recent commits: oldest-first, last is H
        assert d["recent_commits"][-1]["hash"] == shas["H"][:7]
        assert len(d["recent_commits"]) == 4  # A B C H

    def test_feature_branch_section(self, topology):
        local = topology["local"]
        shas = topology["shas"]
        from conftest import git
        git(local, "checkout", "-q", "feature")
        code, d = gitx(local, "context", "--base", "main")
        assert code == 0

        b = d["branch"]
        assert b["name"] == "feature"
        assert b["base"] == "main"
        assert b["merge_base"] == shas["C"][:7]
        assert b["ahead"] == 2
        assert b["behind"] == 1
        assert [c["hash"] for c in b["unique_commits"]] == [
            shas["D"][:7], shas["E"][:7],
        ]

    def test_unborn_repo_context(self, repo):
        code, d = gitx(repo, "context")
        assert code == 0
        assert d["head"]["is_unborn"] is True
        assert d["branch"]["unique_commits"] == []
        assert d["recent_commits"] == []

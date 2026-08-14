"""gitx branches + gitx branch — exact assertions on the topology."""

from conftest import gitx


class TestBranches:
    def test_topology_branch_overview(self, topology):
        local = topology["local"]
        code, d = gitx(local, "branches", "--base", "main")
        assert code == 0
        assert d["base"] == "main"
        assert d["total"] == 2
        by_name = {b["name"]: b for b in d["branches"]}

        main = by_name["main"]
        assert main["is_base"] is True
        assert main["is_merged"] is True
        assert main["is_current"] is True

        feature = by_name["feature"]
        assert feature["is_base"] is False
        assert feature["is_merged"] is False
        assert feature["is_current"] is False
        assert feature["base"] == "main"
        # feature vs main: D,E ahead; H behind
        assert feature["ahead"] == 2
        assert feature["behind"] == 1
        assert feature["merge_base"] == topology["shas"]["C"][:7]
        assert feature["touched_paths_count"] == 2

    def test_base_resolution_without_flag(self, topology):
        """Remote HEAD (origin/main -> main) resolves automatically."""
        code, d = gitx(topology["local"], "branches")
        assert code == 0
        assert d["base"] == "main"


class TestBranch:
    def test_topology_feature_exact(self, topology):
        local = topology["local"]
        code, d = gitx(local, "branch", "feature", "--base", "main")
        assert code == 0
        shas = topology["shas"]
        # Only D and E belong to feature — never the whole history
        assert d["commit_count"] == 2
        assert [c["hash"] for c in d["unique_commits"]] == [
            shas["D"][:7], shas["E"][:7],
        ]
        assert d["first_commit"]["hash"] == shas["D"][:7]
        assert d["last_commit"]["hash"] == shas["E"][:7]
        assert d["authors"] == ["Test User"]
        assert d["touched_paths"] == ["d_file.py", "e_file.py"]
        assert d["merge_base"] == shas["C"][:7]
        assert d["ahead"] == 2
        assert d["behind"] == 1

    def test_base_branch_itself(self, topology):
        code, d = gitx(topology["local"], "branch", "main", "--base", "main")
        assert code == 0
        assert d["is_base"] is True
        # Base branch has no range vs itself: zero *unique* commits,
        # but last_commit still describes HEAD of main.
        assert d["commit_count"] == 0
        assert d["merge_base"] is None
        assert d["last_commit"]["message"] == "H"
        # main has upstream origin/main: H ahead, F+G behind
        assert d["upstream"] == "origin/main"
        assert d["ahead"] == 1
        assert d["behind"] == 2

    def test_branch_not_found_exit_code(self, topology):
        code, d = gitx(topology["local"], "branch", "nope")
        assert code == 1
        assert d["ok"] is False
        assert d["error"]["code"] == "BRANCH_NOT_FOUND"

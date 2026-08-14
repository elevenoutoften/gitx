"""Uniform error reporting for machine-facing output.

Every command failure produces a stable JSON envelope on stdout and a
non-zero process exit code:

    {"ok": false, "error": {"code": "NOT_GIT_REPOSITORY", "message": "..."}}

Successful output carries no envelope — commands print their schema
directly. Absence of the error shape plus exit code 0 is the success
contract.
"""

import json
import sys

from gitx.git import GitError

EXIT_ERROR = 1
EXIT_USAGE = 2


def fail_git(err: GitError) -> None:
    """Print a GitError as the error envelope and exit non-zero."""
    print(json.dumps({"ok": False, "error": {"code": err.code, "message": err.message}}, indent=2))
    sys.exit(EXIT_ERROR)


def fail(code: str, message: str) -> None:
    """Print an error envelope and exit non-zero."""
    print(json.dumps({"ok": False, "error": {"code": code, "message": message}}, indent=2))
    sys.exit(EXIT_ERROR)

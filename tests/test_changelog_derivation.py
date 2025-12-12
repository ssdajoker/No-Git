import os
import subprocess
from pathlib import Path

from nogit.derive.changelog import categorize_commit, derive_changelog
from nogit.state import State
from nogit.vcs.git_cli import get_adapter


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def _commit(cwd: Path, message: str, date: str) -> None:
    env = os.environ.copy()
    env.update({"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    _git(cwd, "add", "-A", env=env)
    _git(cwd, "commit", "-m", message, env=env)


def test_categorize_commit():
    assert categorize_commit("feat: add api") == ("Added", "add api")
    assert categorize_commit("fix: bug") == ("Fixed", "bug")
    assert categorize_commit("docs: update") == ("Changed", "update")
    assert categorize_commit("chore: clean", ignore=("chore",)) is None
    assert categorize_commit("misc change") == ("Changed", "misc change")


def test_changelog_derivation(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")

    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _commit(repo, "chore: init", "2021-01-01T00:00:00+00:00")
    _git(repo, "tag", "v0.1.0")

    (repo / "file.txt").write_text("hello world", encoding="utf-8")
    _commit(repo, "feat: add feature", "2021-01-02T00:00:00+00:00")
    (repo / "file2.txt").write_text("fix", encoding="utf-8")
    _commit(repo, "fix: bug fix", "2021-01-03T00:00:00+00:00")

    state = State.from_dict(
        {
            "project": "Demo",
            "lineage": "main",
            "version": "0.1.0",
            "phase": 2,
            "status": "ok",
            "backend": {"type": "git", "trunk": "main", "repo_path": str(repo)},
            "gates": {"tests_command": "echo ok"},
            "derivation": {"tag_prefix": "v", "ignore_types": []},
        }
    )

    adapter = get_adapter(str(repo))
    changelog = derive_changelog(state, adapter)
    assert "## [Unreleased]" in changelog
    assert "- add feature" in changelog
    assert "- bug fix" in changelog
    assert "## [v0.1.0] - 2021-01-01" in changelog

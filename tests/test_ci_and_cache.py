import json
import subprocess
from pathlib import Path

from nogit import cli
from nogit.ci import emit_event, ingest_event, load_latest_event
from tools.nogit_helper import build_cache


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True)


def _commit(cwd: Path, msg: str, date: str):
    env = {
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_DATE": date,
        "GIT_AUTHOR_NAME": "Tester",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Tester",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(["git", "add", "-A"], cwd=cwd, check=True, env=env)
    subprocess.run(["git", "commit", "-m", msg], cwd=cwd, check=True, env=env)


def setup_state(repo: Path, version: str = "0.5.0") -> Path:
    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        f"""project: Demo\nlineage: main\nversion: {version}\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\n  coverage:\n    enabled: false\n    min_percent: null\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    return state_path


def test_ci_emit_ingest_status(tmp_path: Path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _commit(repo, "chore: seed", "2021-01-01T00:00:00+00:00")
    state_path = setup_state(repo)
    cli.main(["--state", str(state_path), "fix"])

    out = repo / "reports/ci/nogit_ci_event.json"
    cli.main(["--state", str(state_path), "ci", "emit", "--out", str(out)])
    assert out.exists()
    data = json.loads(out.read_text())
    assert data["schema_version"] == "1.0.0"

    cli.main(["--state", str(state_path), "ci", "ingest", str(out)])
    latest = repo / "reports/ci/latest.json"
    assert latest.exists()

    code = cli.main(["--state", str(state_path), "ci", "status"])
    assert code == 0
    assert "drift" in capsys.readouterr().out


def test_cache_helper_builds_cache(tmp_path: Path):
    repo = tmp_path / "repo2"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _commit(repo, "chore: seed", "2021-01-01T00:00:00+00:00")
    state_path = setup_state(repo, version="0.5.1")
    cache = build_cache(state_path, cache_path=repo / ".nogit_cache.json")
    assert cache["version"] == "0.5.1"
    assert (repo / ".nogit_cache.json").exists()

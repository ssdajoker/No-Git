import json
import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def _init_repo(base: Path) -> Path:
    repo = base / "repo_giga"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "feat: seed")
    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 1.0.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: add state")
    return state_path


def test_giga_audit_reports_created_and_stable(tmp_path: Path):
    state_path = _init_repo(tmp_path)
    repo = state_path.parent
    # align derived outputs
    cli.main(["--state", str(state_path), "fix"])
    code = cli.main(["--state", str(state_path), "audit", "--giga", "--strict", "--json"])
    assert code == 0
    audit_md = repo / "reports" / "GIGA_AUDIT.md"
    audit_json = repo / "reports" / "GIGA_AUDIT.json"
    score_json = repo / "reports" / "GIGA_SCORECARD.json"
    assert audit_md.exists()
    assert audit_json.exists()
    assert score_json.exists()
    data = json.loads(audit_json.read_text(encoding="utf-8"))
    assert set(data["scorecard"].keys()) == {"AX1", "AX2", "AX3", "AX4", "AX5", "AX6"}
    assert set(data["scorecard"].values()) <= {"+", "0", "-"}
    first_md = audit_md.read_text(encoding="utf-8")
    # rerun to ensure determinism
    cli.main(["--state", str(state_path), "audit", "--giga", "--strict"])
    second_md = audit_md.read_text(encoding="utf-8")
    assert first_md == second_md

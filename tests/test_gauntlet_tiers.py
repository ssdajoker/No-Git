import json
import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def _setup_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo_gauntlet"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo
lineage: main
version: 1.1.0
phase: 3
status: ready
backend:
  type: git
  trunk: main
  repo_path: .
gates:
  tests_command: python3 -c "print('ok')"
  require_green_for_release: true
  require_clean_worktree_for_release: true
transport:
  mode: offline
  preferred: bundle
  bundle_refs: --all
  include_tags: true
  output_dir: dist
  name_template: "demo-{version}-{sha}"
  handoff_instructions: true
derivation:
  timezone: UTC
  ignore_types: [chore]
  section_order: [Added, Changed, Fixed, Removed]
""",
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: seed")
    return state_path


def test_gauntlet_tier3_generates_reports(tmp_path: Path):
    state_path = _setup_repo(tmp_path)
    repo = state_path.parent
    cli.main(["--state", str(state_path), "fix"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: align derived outputs")
    code = cli.main(["--state", str(state_path), "gauntlet", "--tier", "3"])
    assert code == 0
    report_json = repo / "reports" / "gauntlet" / "tier_3.json"
    assert report_json.exists()
    data = json.loads(report_json.read_text(encoding="utf-8"))
    names = [s["name"] for s in data["steps"]]
    assert "capsule_build" in names
    assert "bundle_round_trip" in names
    assert data["success"] is True

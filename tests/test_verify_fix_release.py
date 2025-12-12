import os
import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def _commit_all(cwd: Path, message: str) -> None:
    _git(cwd, "add", "-A")
    _git(cwd, "commit", "-m", message)


def test_fix_and_verify_and_release(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _commit_all(repo, "chore: seed")

    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.2.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\nderivation:\n  timezone: UTC\n  ignore_types: [chore]\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )

    code = cli.main(["--state", str(state_path), "fix"])
    assert code == 0
    assert (repo / "reports" / "nogit_purpose_map.json").exists()
    assert (repo / "reports" / "nogit_audit.md").exists()
    code = cli.main(["--state", str(state_path), "verify"])
    assert code == 0

    # Release should fail when dirty
    dirty_code = cli.main(["--state", str(state_path), "release"])
    assert dirty_code != 0

    _commit_all(repo, "chore: apply nogit outputs")
    code = cli.main(["--state", str(state_path), "release"])
    assert code == 0
    tags = subprocess.check_output(["git", "tag"], cwd=repo, text=True).strip().splitlines()
    assert "v0.2.0" in tags

    # Drift detection
    readme_path = repo / "README.md"
    readme_path.write_text(readme_path.read_text(encoding="utf-8") + "extra", encoding="utf-8")
    drift_code = cli.main(["--state", str(state_path), "verify"])
    assert drift_code == 1

def test_verify_enforces_coverage(tmp_path: Path, capsys):
    repo = tmp_path / "repo_coverage"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _commit_all(repo, "chore: seed")

    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.4.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\n  coverage:\n    enabled: true\n    min_percent: 80\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )

    # generate derived outputs
    cli.main(["--state", str(state_path), "fix"])

    # create low coverage xml
    coverage_xml = repo / "coverage.xml"
    coverage_xml.write_text('<coverage line-rate="0.5"></coverage>', encoding="utf-8")
    code = cli.main(["--state", str(state_path), "verify"])
    assert code == 1
    assert "coverage" in capsys.readouterr().out.lower()

    # raise coverage to pass
    coverage_xml.write_text('<coverage line-rate="0.9"></coverage>', encoding="utf-8")
    code = cli.main(["--state", str(state_path), "verify"])
    assert code == 0

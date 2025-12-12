import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True)


def test_doctor_and_audit_outputs(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: seed")

    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.3.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )

    # doctor output
    code = cli.main(["--state", str(state_path), "doctor"])
    assert code == 0
    stdout = capsys.readouterr().out
    assert "Doctor report:" in stdout
    assert "Working tree clean" in stdout

    # audit generates reports
    code = cli.main(["--state", str(state_path), "audit"])
    assert code == 0
    stdout = capsys.readouterr().out
    assert "Generated audit reports:" in stdout
    assert (repo / "reports" / "nogit_purpose_map.json").exists()
    assert (repo / "reports" / "nogit_audit.md").exists()
    assert (repo / "reports" / "nogit_cohesion.md").exists()


def test_mommy_guidance_on_drift(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: seed")

    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.3.1\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )

    # create expected outputs but leave drift by modifying README after fix
    cli.main(["--state", str(state_path), "fix"])
    readme_path = repo / "README.md"
    readme_path.write_text("# Broken content\n", encoding="utf-8")

    code = cli.main(["--mommy", "--state", str(state_path), "verify"])
    assert code == 1
    stdout = capsys.readouterr().out
    assert "Drift detected" in stdout
    assert "Mommy mode" in stdout

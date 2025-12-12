import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def test_push_blocked_offline(tmp_path: Path, capsys):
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
        """project: Demo\nlineage: main\nversion: 0.7.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\n  coverage:\n    enabled: false\n    min_percent: null\ntransport:\n  mode: offline\n  preferred: bundle\n  allow_remote_ops: false\n  require_capsule_for_release: true\n  required_refs: --all\n  include_tags: true\n  output_dir: dist\n  name_template: \"demo-{version}-{sha}\"\n  handoff_instructions: true\nderivation:\n  timezone: UTC\n  ignore_types: [chore]\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    cli.main(["--state", str(state_path), "fix"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: apply nogit outputs")
    code = cli.main(["--state", str(state_path), "push"])
    assert code == 1
    out = capsys.readouterr().out.lower()
    assert "disallowed" in out or "offline" in out


def test_release_creates_capsule(tmp_path: Path):
    repo = tmp_path / "repo2"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: seed")
    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.7.1\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\n  coverage:\n    enabled: false\n    min_percent: null\ntransport:\n  mode: offline\n  preferred: bundle\n  allow_remote_ops: false\n  require_capsule_for_release: true\n  required_refs: --all\n  include_tags: true\n  output_dir: dist\n  name_template: \"demo-{version}-{sha}\"\n  handoff_instructions: true\nderivation:\n  timezone: UTC\n  ignore_types: [chore]\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    cli.main(["--state", str(state_path), "fix"])
    # commit derived outputs
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: apply nogit outputs")
    # ensure clean
    _git(repo, "status")
    code = cli.main(["--state", str(state_path), "release"])
    assert code == 0
    dist = repo / "dist"
    assert dist.exists()
    assert any(p.suffix == ".bundle" for p in dist.iterdir())

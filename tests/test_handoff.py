import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def test_handoff_bundle(tmp_path: Path):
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
        """project: Demo\nlineage: main\nversion: 0.6.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\n  coverage:\n    enabled: false\n    min_percent: null\ntransport:\n  mode: offline\n  preferred: bundle\n  bundle_refs: --all\n  include_tags: true\n  output_dir: dist\n  name_template: \"demo-{version}-{sha}\"\n  handoff_instructions: true\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    cli.main(["--state", str(state_path), "fix"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: apply nogit outputs")
    code = cli.main(["--state", str(state_path), "handoff", "bundle"])
    assert code == 0
    bundle = repo / "dist"
    assert any(p.suffix == ".bundle" for p in bundle.iterdir())
    assert (bundle / "handoff.md").exists()


def test_handoff_mbox(tmp_path: Path):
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
        """project: Demo\nlineage: main\nversion: 0.6.1\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\n  coverage:\n    enabled: false\n    min_percent: null\ntransport:\n  mode: offline\n  preferred: mbox\n  bundle_refs: --all\n  include_tags: true\n  output_dir: dist\n  name_template: \"demo-{version}-{sha}\"\n  handoff_instructions: true\nderivation:\n  timezone: UTC\n  ignore_types: []\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )

    code = cli.main(["--state", str(state_path), "handoff", "mbox"])
    assert code == 0
    dist = repo / "dist"
    assert any(p.suffix == ".mbox" for p in dist.iterdir())
    assert (dist / "handoff.md").exists()

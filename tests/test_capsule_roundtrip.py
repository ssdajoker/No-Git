import subprocess
from pathlib import Path

from nogit import cli


def _git(cwd: Path, *args: str, env=None) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


def _seed_repo(repo: Path):
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "file.txt").write_text("hello", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "feat: seed")


def test_capsule_round_trip(tmp_path: Path):
    repo = tmp_path / "src"
    repo.mkdir()
    _seed_repo(repo)
    state_path = repo / "nogit_state.yaml"
    state_path.write_text(
        """project: Demo\nlineage: main\nversion: 0.9.0\nphase: 3\nstatus: ready\nbackend:\n  type: git\n  trunk: main\n  repo_path: .\n  tag_prefix: v\ngates:\n  tests_command: python3 -c \"print('ok')\"\n  require_green_for_release: true\n  require_clean_worktree_for_release: true\ntransport:\n  mode: offline\n  preferred: bundle\n  bundle_refs: --all\n  include_tags: true\n  output_dir: dist\n  name_template: "demo-{version}-{sha}"\n  handoff_instructions: true\nderivation:\n  timezone: UTC\n  ignore_types: [chore]\n  section_order: [Added, Changed, Fixed, Removed]\n""",
        encoding="utf-8",
    )
    cli.main(["--state", str(state_path), "fix"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "chore: apply nogit outputs")

    # Build capsule
    code = cli.main(["--state", str(state_path), "capsule", "build"])
    assert code == 0
    capsule_dir = repo / "dist" / "capsules"
    bundle = next(capsule_dir.rglob("repo.bundle"))
    snapshot = next(capsule_dir.rglob("nogit_state_snapshot.json"))
    assert bundle.exists()
    assert snapshot.exists()

    # Simulate receiving machine: verify capsule and clone bundle
    recv = tmp_path / "recv"
    recv.mkdir()
    clone_dir = recv / "clone"
    _git(recv, "clone", str(bundle), str(clone_dir))
    code = cli.main(["--state", str(state_path), "capsule", "verify", "--path", str(bundle.parent)])
    assert code == 0

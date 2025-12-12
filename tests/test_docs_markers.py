from pathlib import Path
import subprocess

from nogit.derive.docs import derive_docs
from nogit.derive.markers import inject_markers
from nogit.state import State
from nogit.vcs.git_cli import get_adapter


def test_marker_injection_preserves_outside_text():
    original = "before\n<!-- NOGIT:BEGIN Block -->old<!-- NOGIT:END Block -->\nafter\n"
    updated = inject_markers(original, {"Block": "new"})
    assert "before\n" in updated
    assert "new" in updated
    assert "after" in updated


def test_derive_docs_updates_blocks(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / "seed.txt").write_text("seed", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "chore: seed"], cwd=repo, check=True)
    (repo / "README.md").write_text(
        "# Title\n\n<!-- NOGIT:BEGIN Status Summary --><!-- NOGIT:END Status Summary -->\n"
        "<!-- NOGIT:BEGIN Command Index --><!-- NOGIT:END Command Index -->\n"
        "<!-- NOGIT:BEGIN Mommy Quickstart --><!-- NOGIT:END Mommy Quickstart -->\n",
        encoding="utf-8",
    )
    (repo / "docs").mkdir()
    (repo / "docs" / "SETUP.md").write_text("<!-- NOGIT:BEGIN CLI Quickstart --><!-- NOGIT:END CLI Quickstart -->\n", encoding="utf-8")

    state = State.from_dict(
        {
            "project": "Demo",
            "lineage": "main",
            "version": "1.0.0",
            "phase": 2,
            "status": "ok",
            "backend": {"type": "git", "trunk": "main", "repo_path": str(repo)},
            "gates": {"tests_command": "echo ok"},
        }
    )
    adapter = get_adapter(str(repo))
    outputs = derive_docs(state, adapter, repo / "README.md", extra_block_targets=(repo / "docs" / "SETUP.md",))
    readme_content = outputs[repo / "README.md"]
    assert "Status Summary" in readme_content
    assert "Project: Demo" in readme_content
    assert "Command Index" in readme_content
    assert "Mommy Quickstart" in readme_content
    quickstart_content = outputs[repo / "docs" / "SETUP.md"]
    assert "CLI Quickstart" in quickstart_content
    assert "python -m nogit fix" in quickstart_content

from pathlib import Path

import subprocess

from nogit.policy import decide
from nogit.state import State


def _state(tmp_path: Path, mode: str = "offline") -> State:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=tmp_path, check=True)
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "chore: seed"], cwd=tmp_path, check=True)
    return State.from_dict(
        {
            "project": "Demo",
            "lineage": "main",
            "version": "0.1.0",
            "phase": 3,
            "status": "ready",
            "backend": {"type": "git", "trunk": "main", "repo_path": str(tmp_path)},
            "gates": {"tests_command": "python3 -c \"print('ok')\""},
            "transport": {"mode": mode, "allow_remote_ops": False},
        }
    )


def test_decide_offline_recommends_bundle(tmp_path: Path):
    state = _state(tmp_path, mode="offline")
    decision = decide(state, goal="ship", net_ok=False)
    assert decision.allowed_ops["push"] is False
    assert any("bundle" in rec for rec in decision.recommendations)


def test_decide_online_allows_push(tmp_path: Path):
    state = _state(tmp_path, mode="online")
    decision = decide(state, goal="ship", net_ok=True)
    assert decision.allowed_ops["push"] is True

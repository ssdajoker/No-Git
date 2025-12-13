import json
import subprocess
from pathlib import Path

from nogit.gam import run_gam_ship_audit
from nogit.state import State


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True)


def _state(repo: Path) -> State:
    return State.from_dict(
        {
            "project": "Demo",
            "lineage": "main",
            "version": "1.0.0",
            "phase": 3,
            "status": "ready",
            "backend": {"type": "git", "trunk": "main", "repo_path": str(repo), "tag_prefix": "v"},
            "gates": {"tests_command": "python -c \"print('ok')\""},
            "derivation": {"timezone": "UTC", "ignore_types": [], "section_order": ["Added", "Changed", "Fixed", "Removed"]},
        }
    )


def test_gam_audit_writes_outputs_without_run(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "remote", "add", "origin", "https://example.com/repo.git")
    (repo / "pyproject.toml").write_text(
        "\n".join(
            [
                "[build-system]",
                "requires = ['setuptools>=68', 'wheel']",
                "build-backend = 'setuptools.build_meta'",
                "",
                "[project]",
                "name = 'nogit'",
                "dynamic = ['version']",
                "",
                "[project.scripts]",
                "nogit = 'nogit.__main__:main'",
                "",
            ]
        ),
        encoding="utf-8",
    )

    out, code = run_gam_ship_audit(_state(repo), run=False)
    assert code == 0
    assert out["markdown"].exists()
    assert out["json"].exists()
    assert out["scorecard"].exists()
    data = json.loads(out["scorecard"].read_text(encoding="utf-8"))
    assert data["AX1"] == "0"
    assert data["AX2"] == "0"


def test_gam_audit_marks_packaging_minus_when_pyproject_missing(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "remote", "add", "origin", "https://example.com/repo.git")
    out, code = run_gam_ship_audit(_state(repo), run=False)
    assert code == 1
    data = json.loads(out["scorecard"].read_text(encoding="utf-8"))
    assert data["AX1"] == "-"


def test_gam_audit_grades_packaging_plus_from_install_log(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "remote", "add", "origin", "https://example.com/repo.git")
    (repo / "pyproject.toml").write_text(
        "\n".join(
            [
                "[build-system]",
                "requires = ['setuptools>=68', 'wheel']",
                "build-backend = 'setuptools.build_meta'",
                "",
                "[project]",
                "name = 'nogit'",
                "dynamic = ['version']",
                "",
                "[project.scripts]",
                "nogit = 'nogit.__main__:main'",
                "",
            ]
        ),
        encoding="utf-8",
    )
    proofs = repo / "reports" / "proofs"
    proofs.mkdir(parents=True, exist_ok=True)
    (proofs / "install.log").write_text(
        "\n".join(
            [
                "# N0 smoke_install",
                "# CWD: /tmp",
                "# CMD: bash scripts/smoke_install.sh",
                "# EXIT: 0",
                "# --- STDOUT ---",
                "smoke ok",
                "# --- STDERR ---",
                "",
                "# N0 python -m build",
                "# CWD: /tmp",
                "# CMD: python -m build",
                "# EXIT: 0",
                "# --- STDOUT ---",
                "",
                "# --- STDERR ---",
                "",
                "# N0 pipx nogit verify",
                "# CWD: /tmp",
                "# CMD: nogit verify",
                "# EXIT: 0",
                "# --- STDOUT ---",
                "",
                "# --- STDERR ---",
                "",
                "# N0 pipx nogit gauntlet tier0",
                "# CWD: /tmp",
                "# CMD: nogit gauntlet --tier 0",
                "# EXIT: 0",
                "# --- STDOUT ---",
                "",
                "# --- STDERR ---",
                "",
                "# N0 pipx uninstall",
                "# CWD: /tmp",
                "# CMD: pipx uninstall nogit",
                "# EXIT: 0",
                "# --- STDOUT ---",
                "",
                "# --- STDERR ---",
                "",
                "",
            ]
        ),
        encoding="utf-8",
    )

    out, code = run_gam_ship_audit(_state(repo), run=False)
    assert code == 0
    data = json.loads(out["scorecard"].read_text(encoding="utf-8"))
    assert data["AX1"] == "+"


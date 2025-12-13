from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import tomllib  # py311+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore

from .lock import atomic_write
from .state import State
from .vcs.git_cli import get_adapter


AXES = {
    "AX1": "Packaging/Install Reality",
    "AX2": "Remote Git Ops",
    "AX3": "Remote CI/CD Proof",
    "AX4": "Transport (Bundle/Capsule)",
    "AX5": "Portable Vault Backup (Optional)",
    "AX6": "Release Ritual (Discipline)",
}


@dataclass
class AxisResult:
    axis: str
    status: str  # -, 0, +
    reason: str
    fix: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class StepResult:
    name: str
    ok: bool
    detail: str
    evidence: List[str] = field(default_factory=list)


def _section_exit_code(log_text: str, title: str) -> Optional[int]:
    pattern = re.compile(
        rf"^# {re.escape(title)}\n.*?^# EXIT: (?P<code>\d+)$",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(log_text)
    if not match:
        return None
    try:
        return int(match.group("code"))
    except Exception:
        return None


def _git(root: Path, *args: str) -> str:
    return (
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)
        .stdout.strip()
    )


def _safe_git(root: Path, *args: str) -> str:
    try:
        return _git(root, *args)
    except Exception:
        return ""


def _append_log(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(text)
        if text and not text.endswith("\n"):
            fh.write("\n")


def _write_command_log(
    log_path: Path, *, title: str, cwd: Path, cmd: List[str], proc: subprocess.CompletedProcess[str], append: bool = True
) -> None:
    header = [
        f"# {title}",
        f"# CWD: {cwd}",
        f"# CMD: {' '.join(cmd)}",
        f"# EXIT: {proc.returncode}",
        "# --- STDOUT ---",
        (proc.stdout or "").rstrip(),
        "# --- STDERR ---",
        (proc.stderr or "").rstrip(),
        "",
    ]
    if append:
        _append_log(log_path, "\n".join(header).rstrip() + "\n")
    else:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("\n".join(header).rstrip() + "\n", encoding="utf-8")


def _run(
    cmd: List[str],
    *,
    cwd: Path,
    env: Optional[Dict[str, str]] = None,
    timeout: Optional[int] = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
    )

def _toml_ok(root: Path) -> Tuple[bool, str]:
    pyproject = root / "pyproject.toml"
    if not pyproject.exists():
        return False, "pyproject.toml missing"
    if tomllib is None:
        return False, "tomllib unavailable (requires Python 3.11+)"
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"pyproject.toml unreadable ({exc})"
    project = data.get("project") or {}
    scripts = project.get("scripts") or {}
    entry = scripts.get("nogit")
    if entry != "nogit.__main__:main":
        return False, "console script missing (project.scripts.nogit)"
    dynamic = project.get("dynamic") or []
    if "version" not in dynamic:
        return False, "project.dynamic missing version"
    return True, "pyproject.toml packaging fields present"


def _ensure_ci_run_template(path: Path) -> None:
    if path.exists():
        return
    template = "\n".join(
        [
            "# Paste the GitHub Actions run URL and artifact names here.",
            "# Example:",
            "# run_url: https://github.com/<org>/<repo>/actions/runs/<id>",
            "# artifacts:",
            "# - nogit-artifacts",
            "# - nogit-artifacts-tier-5",
            "",
        ]
    )
    atomic_write(path, template)


def _ci_run_proof(path: Path) -> Tuple[bool, str]:
    if not path.exists():
        return False, "ci_run.txt missing"
    text = path.read_text(encoding="utf-8")
    url_ok = "https://github.com/" in text and "/actions/runs/" in text
    artifacts_ok = "artifacts" in text and ("nogit-artifacts" in text or "reports/**" in text or "dist/**" in text)
    if url_ok and artifacts_ok:
        return True, "CI run URL and artifact list recorded"
    return False, "CI run proof incomplete (need run URL + artifact names)"


def _capsule_latest(root: Path) -> Optional[Path]:
    capsules = root / "dist" / "capsules"
    if not capsules.exists():
        return None
    candidates = [p for p in capsules.iterdir() if p.is_dir()]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def _capsule_ok(root: Path) -> Tuple[bool, str, Optional[Path]]:
    latest = _capsule_latest(root)
    if latest is None:
        return False, "No capsule found in dist/capsules", None
    bundle = latest / "repo.bundle"
    snap = latest / "nogit_state_snapshot.json"
    if not bundle.exists():
        return False, f"Capsule missing bundle: {bundle}", latest
    if not snap.exists():
        return False, f"Capsule missing snapshot: {snap}", latest
    return True, f"Capsule present: {latest.name}", latest


def _write_audit_outputs(root: Path, result: Dict[str, Any]) -> Dict[str, Path]:
    reports_dir = root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    md_path = reports_dir / "GAM_V1_SHIP_AUDIT.md"
    json_path = reports_dir / "GAM_V1_SHIP_AUDIT.json"
    score_path = reports_dir / "GAM_V1_SCORECARD.json"

    axes: List[Dict[str, Any]] = result["axes"]
    scorecard = result["scorecard"]

    lines = [
        "# GAM Audit: No-git v1.0 Ship Readiness (GAM/1.0 + Network-ON)",
        f"- SHA: {result['header'].get('sha', '(unknown)')}",
        f"- Branch: {result['header'].get('branch', '(unknown)')}",
        f"- Version: {result['header'].get('version', '(unknown)')}",
        f"- Remote: {result['header'].get('remote', '(none)')}",
        "",
        "## Scorecard",
    ]
    for axis in axes:
        lines.append(f"- {axis['axis']} ({AXES.get(axis['axis'], '')}): {axis['status']} — {axis['reason']}")
        if axis.get("evidence"):
            for ev in axis["evidence"]:
                lines.append(f"  - evidence: {ev}")
    lines.append("")
    lines.append("## Gauntlet Steps (Network-ON)")
    for step in result.get("steps", []):
        lines.append(f"- {step['name']}: {'ok' if step['ok'] else 'fail'} ({step['detail']})")
        for ev in step.get("evidence", []):
            lines.append(f"  - evidence: {ev}")
    lines.append("")
    lines.append("## Outputs")
    proofs = result.get("proofs", {})
    for key, path in sorted(proofs.items()):
        lines.append(f"- {key}: {path}")
    lines.append("")
    lines.append("## Reproduce")
    lines.append("- Evaluate only: `python -m nogit audit --gam-ship`")
    lines.append("- Run proofs (may use network): `python -m nogit audit --gam-ship --run`")
    lines.append("")

    atomic_write(md_path, "\n".join(lines).rstrip() + "\n")
    atomic_write(json_path, json.dumps(result, indent=2, sort_keys=True) + "\n")
    atomic_write(score_path, json.dumps(scorecard, indent=2, sort_keys=True) + "\n")
    return {"markdown": md_path, "json": json_path, "scorecard": score_path}


def run_gam_ship_audit(state: State, run: bool = False, strict: bool = False) -> Tuple[Dict[str, Path], int]:
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    proofs_dir = root / "reports" / "proofs"
    install_log = proofs_dir / "install.log"
    remote_git_log = proofs_dir / "remote_git.log"
    ci_run_txt = proofs_dir / "ci_run.txt"
    vault_log = proofs_dir / "vault_backup.log"

    proofs_dir.mkdir(parents=True, exist_ok=True)
    _ensure_ci_run_template(ci_run_txt)
    if not vault_log.exists():
        atomic_write(vault_log, "# Vault backup proof (optional). Not implemented in this repo.\n")

    header = {
        "sha": _safe_git(root, "rev-parse", "HEAD"),
        "branch": _safe_git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        "remote": _safe_git(root, "config", "--get", "remote.origin.url"),
        "version": state.version,
    }

    steps: List[StepResult] = []

    if run:
        install_log.unlink(missing_ok=True)
        remote_git_log.unlink(missing_ok=True)

        # N0: install reality (smoke + build wheel/sdist + pipx)
        proc = _run(["bash", str(root / "scripts" / "smoke_install.sh")], cwd=root, timeout=900)
        _write_command_log(install_log, title="N0 smoke_install", cwd=root, cmd=["bash", "scripts/smoke_install.sh"], proc=proc, append=False)
        steps.append(
            StepResult(
                name="N0_smoke_install",
                ok=proc.returncode == 0,
                detail="smoke install ok" if proc.returncode == 0 else "smoke install failed",
                evidence=[str(install_log.relative_to(root))],
            )
        )

        build_cmd = [sys.executable, "-m", "build"]
        build_proc = _run(build_cmd, cwd=root, timeout=900)
        if build_proc.returncode != 0 and "No module named build" in (build_proc.stderr or ""):
            install_proc = _run([sys.executable, "-m", "pip", "install", "build"], cwd=root, timeout=900)
            _write_command_log(install_log, title="N0 install build", cwd=root, cmd=install_proc.args if isinstance(install_proc.args, list) else [str(install_proc.args)], proc=install_proc)
            build_proc = _run(build_cmd, cwd=root, timeout=900)
        _write_command_log(install_log, title="N0 python -m build", cwd=root, cmd=build_cmd, proc=build_proc)
        steps.append(
            StepResult(
                name="N0_build",
                ok=build_proc.returncode == 0,
                detail="sdist+wheel built" if build_proc.returncode == 0 else "build failed",
                evidence=[str(install_log.relative_to(root))],
            )
        )

        # pipx proof: install wheel, run basic commands, uninstall
        dist_dir = root / "dist"
        wheels = sorted(dist_dir.glob("*.whl"))
        wheel_path = wheels[-1] if wheels else None
        pipx_ok = False
        if wheel_path is not None:
            pipx_home = proofs_dir / "pipx_home"
            pipx_bin = proofs_dir / "pipx_bin"
            pipx_man = proofs_dir / "pipx_man"
            pip_cache = proofs_dir / "pip_cache"
            for p in (pipx_home, pipx_bin, pipx_man, pip_cache):
                p.mkdir(parents=True, exist_ok=True)
            env = os.environ.copy()
            env.update(
                {
                    "PIPX_HOME": str(pipx_home),
                    "PIPX_BIN_DIR": str(pipx_bin),
                    "PIPX_MAN_DIR": str(pipx_man),
                    "PIP_CACHE_DIR": str(pip_cache),
                }
            )
            pipx_install = _run(
                ["pipx", "install", "--force", str(wheel_path)],
                cwd=root,
                env=env,
                timeout=900,
            )
            _write_command_log(install_log, title="N0 pipx install wheel", cwd=root, cmd=["pipx", "install", "--force", str(wheel_path)], proc=pipx_install)
            nogit_bin = pipx_bin / ("nogit.exe" if os.name == "nt" else "nogit")
            if pipx_install.returncode == 0 and nogit_bin.exists():
                probe_repo = proofs_dir / "pipx_probe_repo"
                if probe_repo.exists():
                    shutil.rmtree(probe_repo)
                probe_repo.mkdir(parents=True, exist_ok=True)
                _run(["git", "init", "-q"], cwd=probe_repo, timeout=60)
                _run(["git", "config", "user.email", "pipx@example.com"], cwd=probe_repo, timeout=60)
                _run(["git", "config", "user.name", "Pipx"], cwd=probe_repo, timeout=60)
                (probe_repo / "file.txt").write_text("hello\n", encoding="utf-8")
                _run(["git", "add", "-A"], cwd=probe_repo, timeout=60)
                _run(["git", "commit", "-qm", "chore: seed"], cwd=probe_repo, timeout=60)
                (probe_repo / "nogit_state.yaml").write_text(
                    "\n".join(
                        [
                            "project: Pipx Demo",
                            "lineage: main",
                            f"version: {state.version}",
                            "phase: 3",
                            "status: ready",
                            "backend:",
                            "  type: git",
                            "  trunk: main",
                            "  repo_path: .",
                            "  tag_prefix: v",
                            "gates:",
                            '  tests_command: python -c "print(\'ok\')"',
                            "  require_green_for_release: true",
                            "  require_clean_worktree_for_release: true",
                            "derivation:",
                            "  timezone: UTC",
                            "  ignore_types: [chore]",
                            "  section_order: [Added, Changed, Fixed, Removed]",
                            "",
                        ]
                    ),
                    encoding="utf-8",
                )
                v = _run([str(nogit_bin), "--version"], cwd=probe_repo, env=env, timeout=60)
                _write_command_log(install_log, title="N0 pipx nogit --version", cwd=probe_repo, cmd=[str(nogit_bin), "--version"], proc=v)
                h = _run([str(nogit_bin), "--help"], cwd=probe_repo, env=env, timeout=60)
                _write_command_log(install_log, title="N0 pipx nogit --help", cwd=probe_repo, cmd=[str(nogit_bin), "--help"], proc=h)
                vf = _run([str(nogit_bin), "--state", "nogit_state.yaml", "verify"], cwd=probe_repo, env=env, timeout=900)
                _write_command_log(install_log, title="N0 pipx nogit verify", cwd=probe_repo, cmd=[str(nogit_bin), "--state", "nogit_state.yaml", "verify"], proc=vf)
                g0 = _run([str(nogit_bin), "--state", "nogit_state.yaml", "gauntlet", "--tier", "0"], cwd=probe_repo, env=env, timeout=900)
                _write_command_log(install_log, title="N0 pipx nogit gauntlet tier0", cwd=probe_repo, cmd=[str(nogit_bin), "--state", "nogit_state.yaml", "gauntlet", "--tier", "0"], proc=g0)
                pipx_ok = all(p.returncode == 0 for p in (v, h, vf, g0))
            pipx_uninstall = _run(["pipx", "uninstall", "nogit"], cwd=root, env=env, timeout=300)
            _write_command_log(install_log, title="N0 pipx uninstall", cwd=root, cmd=["pipx", "uninstall", "nogit"], proc=pipx_uninstall)
        steps.append(
            StepResult(
                name="N0_pipx",
                ok=pipx_ok,
                detail="pipx install/run/uninstall ok" if pipx_ok else "pipx proof incomplete",
                evidence=[str(install_log.relative_to(root))],
            )
        )

        # N1: remote git proof (commit + tag + push)
        add = _run(["git", "add", "-A"], cwd=root, timeout=300)
        _write_command_log(remote_git_log, title="N1 git add -A", cwd=root, cmd=["git", "add", "-A"], proc=add, append=False)
        commit = _run(["git", "commit", "-m", "chore: network-on gauntlet proof"], cwd=root, timeout=300)
        _write_command_log(remote_git_log, title="N1 git commit (optional)", cwd=root, cmd=["git", "commit", "-m", "chore: network-on gauntlet proof"], proc=commit)
        tag_name = f"{state.tag_prefix}{state.version}-gauntlet"
        tag = _run(["git", "tag", "-a", tag_name, "-m", "gauntlet proof"], cwd=root, timeout=300)
        _write_command_log(remote_git_log, title="N1 git tag", cwd=root, cmd=["git", "tag", "-a", tag_name, "-m", "gauntlet proof"], proc=tag)
        push = _run(["git", "push", "origin", "HEAD", "--tags"], cwd=root, timeout=900)
        _write_command_log(remote_git_log, title="N1 git push", cwd=root, cmd=["git", "push", "origin", "HEAD", "--tags"], proc=push)
        verify_remote = _run(["git", "ls-remote", "--tags", "origin", tag_name], cwd=root, timeout=300)
        _write_command_log(remote_git_log, title="N1 git ls-remote tag", cwd=root, cmd=["git", "ls-remote", "--tags", "origin", tag_name], proc=verify_remote)
        steps.append(
            StepResult(
                name="N1_remote_git",
                ok=(push.returncode == 0 and verify_remote.returncode == 0 and bool((verify_remote.stdout or "").strip())),
                detail="pushed commit+tag to origin" if push.returncode == 0 else "push failed",
                evidence=[str(remote_git_log.relative_to(root))],
            )
        )

        # N3: capsule build proof (local, but must exist for CI artifact upload)
        cap = _run([sys.executable, "-m", "nogit", "capsule", "build", "--seal"], cwd=root, timeout=900)
        _write_command_log(remote_git_log, title="N3 capsule build", cwd=root, cmd=[sys.executable, "-m", "nogit", "capsule", "build", "--seal"], proc=cap)
        dist_listing = _run(["bash", "-lc", "ls -la dist/"], cwd=root, timeout=60)
        _write_command_log(remote_git_log, title="N3 dist listing", cwd=root, cmd=["bash", "-lc", "ls -la dist/"], proc=dist_listing)
        steps.append(
            StepResult(
                name="N3_capsule",
                ok=cap.returncode == 0,
                detail="capsule built" if cap.returncode == 0 else "capsule build failed",
                evidence=[str(remote_git_log.relative_to(root))],
            )
        )

    axes: List[AxisResult] = []

    # AX1: packaging/install reality
    py_ok, py_reason = _toml_ok(root)
    if not py_ok:
        axes.append(AxisResult("AX1", "-", py_reason, "Add/repair pyproject.toml packaging metadata", evidence=["pyproject.toml"]))
    else:
        install_text = install_log.read_text(encoding="utf-8") if install_log.exists() else ""
        smoke_exit = _section_exit_code(install_text, "N0 smoke_install")
        build_exit = _section_exit_code(install_text, "N0 python -m build")
        pipx_verify_exit = _section_exit_code(install_text, "N0 pipx nogit verify")
        pipx_tier0_exit = _section_exit_code(install_text, "N0 pipx nogit gauntlet tier0")
        pipx_uninstall_exit = _section_exit_code(install_text, "N0 pipx uninstall")
        complete = (
            smoke_exit == 0
            and build_exit == 0
            and pipx_verify_exit == 0
            and pipx_tier0_exit == 0
            and pipx_uninstall_exit == 0
            and "smoke ok" in install_text
        )
        if complete:
            axes.append(
                AxisResult(
                    "AX1",
                    "+",
                    "Install proof present (smoke + wheel/sdist build + pipx)",
                    "Keep packaging proof logs current",
                    evidence=[str(install_log.relative_to(root))],
                )
            )
        else:
            axes.append(
                AxisResult(
                    "AX1",
                    "0",
                    "Packaging config OK; install proof not recorded yet",
                    "Run `python -m nogit audit --gam-ship --run` (writes reports/proofs/install.log)",
                    evidence=[str(install_log.relative_to(root))] if install_log.exists() else [],
                )
            )

    # AX2: remote git ops
    remote = header.get("remote") or ""
    if not remote:
        axes.append(AxisResult("AX2", "-", "remote.origin.url not configured", "Set origin and rerun N1"))
    else:
        remote_text = remote_git_log.read_text(encoding="utf-8") if remote_git_log.exists() else ""
        push_exit = _section_exit_code(remote_text, "N1 git push")
        ls_exit = _section_exit_code(remote_text, "N1 git ls-remote tag")
        if push_exit == 0 and ls_exit == 0:
            axes.append(
                AxisResult(
                    "AX2",
                    "+",
                    "Remote git proof recorded (push + tag)",
                    "Keep remote proof log current",
                    evidence=[str(remote_git_log.relative_to(root))],
                )
            )
        else:
            axes.append(
                AxisResult(
                    "AX2",
                    "0",
                    "Remote configured; push/tag proof not recorded yet",
                    "Run N1 (writes reports/proofs/remote_git.log) and ensure credentials are available",
                    evidence=[str(remote_git_log.relative_to(root))] if remote_git_log.exists() else [],
                )
            )

    # AX3: remote CI/CD proof
    ci_ok, ci_reason = _ci_run_proof(ci_run_txt)
    axes.append(
        AxisResult(
            "AX3",
            "+" if ci_ok else "0",
            ci_reason if not ci_ok else "Actions run URL + artifacts recorded",
            "Paste run URL + artifact names into reports/proofs/ci_run.txt" if not ci_ok else "Keep CI proof current",
            evidence=[str(ci_run_txt.relative_to(root))],
        )
    )

    # AX4: transport bundle/capsule
    cap_ok, cap_reason, cap_dir = _capsule_ok(root)
    axes.append(
        AxisResult(
            "AX4",
            "+" if cap_ok else "0",
            cap_reason if cap_ok else "Capsule proof missing",
            "Run `python -m nogit capsule build --seal` and keep dist/** for CI artifacts",
            evidence=[str(cap_dir.relative_to(root))] if cap_dir else [],
        )
    )

    # AX5: portable vault backup (only if implemented)
    axes.append(
        AxisResult(
            "AX5",
            "0",
            "Vault backup commands not implemented in this repo",
            "Optional: implement nogit backup scan/init/export/restore or explicitly drop vault claim",
            evidence=[str(vault_log.relative_to(root))],
        )
    )

    # AX6: release ritual proof
    release_tag = f"{state.tag_prefix}{state.version}"
    tags = _safe_git(root, "tag", "--list").splitlines()
    if release_tag in tags:
        axes.append(
            AxisResult(
                "AX6",
                "+",
                f"Release tag present locally: {release_tag}",
                "Ensure changelog derivation stable and CI run recorded for this tag",
                evidence=[f"git tag: {release_tag}"],
            )
        )
    else:
        axes.append(
            AxisResult(
                "AX6",
                "0",
                "Release rehearsal not recorded (no release tag present locally)",
                "Run: `python -m nogit fix && python -m nogit verify && python -m nogit gauntlet --tier 5 --json && python -m nogit release`",
            )
        )

    scorecard = {axis.axis: axis.status for axis in axes}
    exit_code = 1 if any(axis.status == "-" for axis in axes) else 0

    result = {
        "profile": "GAM/1.0",
        "header": header,
        "axes": [axis.__dict__ for axis in axes],
        "scorecard": scorecard,
        "steps": [step.__dict__ for step in steps],
        "proofs": {
            "install_log": str(install_log.relative_to(root)),
            "remote_git_log": str(remote_git_log.relative_to(root)),
            "ci_run_txt": str(ci_run_txt.relative_to(root)),
            "vault_backup_log": str(vault_log.relative_to(root)),
        },
        "run": {"run": run, "strict": strict},
    }
    out_paths = _write_audit_outputs(root, result)
    return out_paths, exit_code


__all__ = ["run_gam_ship_audit", "AxisResult", "StepResult", "AXES"]

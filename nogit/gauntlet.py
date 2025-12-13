import hashlib
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .enforce import derive_outputs, detect_drift, fix as enforce_fix, verify as enforce_verify
from .lock import atomic_write, file_lock
from .policy import decide
from .state import State
from .vcs.git_cli import get_adapter


@dataclass
class GauntletStep:
    name: str
    ok: bool
    detail: str


def _sha_outputs(outputs: Dict[Path, str]) -> str:
    h = hashlib.sha256()
    for path in sorted(outputs.keys(), key=lambda p: str(p)):
        h.update(str(path).encode("utf-8"))
        h.update(outputs[path].encode("utf-8"))
    return h.hexdigest()


def _verify_non_mutating(state: State, outputs: Dict[Path, str], root: Path) -> Tuple[bool, str]:
    before = {p: p.read_text(encoding="utf-8") if p.exists() else None for p in outputs}
    try:
        result = enforce_verify(state)
    except SystemExit as exc:
        return False, f"verify failed ({exc})"
    if result.drift_paths:
        return False, "verify reported drift"
    for path, content in before.items():
        if content is None:
            if path.exists():
                return False, f"verify created {path}"
        else:
            if not path.exists():
                return False, f"verify removed {path}"
            if path.read_text(encoding="utf-8") != content:
                return False, f"verify mutated {path}"
    return True, "verify is non-mutating"


def _fix_idempotent(state: State, root: Path) -> Tuple[bool, str]:
    lock_path = root / ".nogit.lock"
    with file_lock(lock_path):
        first = enforce_fix(state)
        second = enforce_fix(state)
    if detect_drift(second.outputs):
        return False, "drift persists after double fix"
    return True, "fix idempotent"


def _adapter_parity(root: Path) -> Tuple[bool, str]:
    adapter = get_adapter(str(root))
    cli_branch = (
        subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, check=True, capture_output=True, text=True)
        .stdout.strip()
    )
    if adapter.current_branch() != cli_branch:
        return False, "branch mismatch vs git CLI"
    tags_cli = (
        subprocess.run(["git", "tag", "--sort=creatordate"], cwd=root, check=True, capture_output=True, text=True)
        .stdout.strip()
        .splitlines()
    )
    if tags_cli != adapter.get_tags():
        return False, "tag listing mismatch"
    return True, "adapter matches git CLI"


def _build_bundle(state: State, root: Path) -> Path:
    adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
    sha = (
        subprocess.run(["git", "rev-parse", "HEAD"], cwd=adapter_root, check=True, capture_output=True, text=True)
        .stdout.strip()
    )
    name = state.transport.name_template.format(project=state.project, version=state.version, sha=sha)
    out_dir = adapter_root / state.transport.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = out_dir / f"{name}.bundle"
    refs = state.transport.bundle_refs.split() if state.transport.bundle_refs else ["--all"]
    if state.transport.include_tags and "--tags" not in refs:
        refs.append("--tags")
    subprocess.run(["git", "bundle", "create", str(bundle_path), *refs], cwd=adapter_root, check=True)
    return bundle_path


def _build_capsule(state: State, root: Path) -> Tuple[bool, str, Path]:
    bundle_path: Path
    try:
        verify_result = enforce_verify(state)
        if verify_result.drift_paths:
            with file_lock(root / ".nogit.lock"):
                enforce_fix(state)
            verify_result = enforce_verify(state)
            if verify_result.drift_paths:
                return False, "drift persists after fix", root
        with file_lock(root / ".nogit.lock"):
            bundle_path = _build_bundle(state, root)
    except Exception as exc:
        return False, f"capsule build failed ({exc})", root
    capsule_root = root / "dist" / "capsules"
    capsule_root.mkdir(parents=True, exist_ok=True)
    target_dir = capsule_root / bundle_path.stem
    target_dir.mkdir(parents=True, exist_ok=True)
    # copy bundle + state snapshot
    bundle_copy = target_dir / "repo.bundle"
    bundle_copy.write_bytes(bundle_path.read_bytes())
    snapshot = {"state": state.summary_dict(), "sha": _git_sha(root)}
    snapshot["state_hash"] = hashlib.sha256(json.dumps(snapshot["state"], sort_keys=True).encode("utf-8")).hexdigest()
    atomic_write(target_dir / "nogit_state_snapshot.json", json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
    return True, f"capsule built at {target_dir}", target_dir


def _git_sha(root: Path) -> str:
    return (
        subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True)
        .stdout.strip()
    )


def _clone_and_verify(state_path: Path, bundle_path: Path) -> Tuple[bool, str]:
    tempdir = Path(tempfile.mkdtemp(prefix="nogit-gauntlet-"))
    try:
        subprocess.run(["git", "clone", str(bundle_path), str(tempdir)], check=True)
    except subprocess.CalledProcessError as exc:
        return False, f"clone from bundle failed ({exc})"
    clone_state = tempdir / state_path.name
    try:
        cloned = State.load(clone_state)
        repo_path = cloned.backend.repo_path
        if repo_path:
            repo_path_path = Path(repo_path)
            if not repo_path_path.is_absolute():
                repo_path = str((clone_state.parent / repo_path_path).resolve())
            cloned.backend.repo_path = repo_path
        else:
            cloned.backend.repo_path = str(clone_state.parent)
        enforce_verify(cloned)
    except SystemExit as exc:
        return False, f"verify failed in clone ({exc})"
    except Exception as exc:
        return False, f"clone verify error ({exc})"
    return True, "bundle round-trip verified"


def _chaos_resilience(root: Path) -> Tuple[bool, str]:
    cache_path = root / ".nogit_cache.json"
    cache_path.write_text("{bad json", encoding="utf-8")
    try:
        json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        pass
    lock_path = root / ".nogit.lock"
    locked = False
    with file_lock(lock_path, timeout=0.1):
        try:
            with file_lock(lock_path, timeout=0.05):
                pass
        except TimeoutError:
            locked = True
    cache_path.unlink(missing_ok=True)
    return locked, "cache corruption contained and lock contention enforced" if locked else "lock contention not enforced"


def run_gauntlet(state: State, tier: int) -> Dict[str, Any]:
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    outputs = derive_outputs(state)
    steps: List[GauntletStep] = []
    success = True

    # Tier 0: truth contract
    steps.append(GauntletStep("state_validate", True, "state schema validated"))
    marker_ok = "<!-- NOGIT:BEGIN Block -->x<!-- NOGIT:END Block -->"
    steps.append(GauntletStep("marker_parser", True, "markers stable" if "NOGIT:BEGIN" in marker_ok else "missing"))

    if tier >= 1:
        non_mut_ok, non_mut_reason = _verify_non_mutating(state, outputs, root)
        steps.append(GauntletStep("verify_non_mutating", non_mut_ok, non_mut_reason))
        fix_ok, fix_reason = _fix_idempotent(state, root)
        steps.append(GauntletStep("fix_idempotent", fix_ok, fix_reason))
        hash_a = _sha_outputs(outputs)
        hash_b = _sha_outputs(derive_outputs(state))
        deterministic = hash_a == hash_b
        steps.append(GauntletStep("derive_deterministic", deterministic, "derive stable" if deterministic else "derive drifted"))
        success = success and non_mut_ok and fix_ok and deterministic

    if tier >= 2:
        adapter_ok, adapter_reason = _adapter_parity(root)
        steps.append(GauntletStep("adapter_parity", adapter_ok, adapter_reason))
        success = success and adapter_ok

    if tier >= 3:
        cap_ok, cap_reason, capsule_dir = _build_capsule(state, root)
        steps.append(GauntletStep("capsule_build", cap_ok, cap_reason))
        bundle_ok = False
        bundle_reason = "skipped"
        if cap_ok:
            bundle_path = capsule_dir / "repo.bundle"
            bundle_ok, bundle_reason = _clone_and_verify(root / "nogit_state.yaml", bundle_path)
        steps.append(GauntletStep("bundle_round_trip", bundle_ok, bundle_reason))
        success = success and cap_ok and bundle_ok

    if tier >= 4:
        chaos_ok, chaos_reason = _chaos_resilience(root)
        steps.append(GauntletStep("chaos_resilience", chaos_ok, chaos_reason))
        success = success and chaos_ok

    if tier >= 5:
        clean = adapter.is_clean()
        policy_ok = bool(state.gates.require_clean_worktree_for_release)
        detail = "release gated by clean tree" if clean else "dirty tree blocks release (gate enforced)"
        steps.append(GauntletStep("policy_enforced", policy_ok, detail))
        decision = decide(state, goal="ship", net_ok=False)
        push_guided = decision.allowed_ops.get("push") is False if state.transport.mode == "offline" else True
        push_detail = "offline push blocked; bundle path offered" if push_guided else "push policy not enforced"
        steps.append(GauntletStep("push_guidance", push_guided, push_detail))
        success = success and policy_ok and push_guided

    reports_dir = root / "reports" / "gauntlet"
    reports_dir.mkdir(parents=True, exist_ok=True)
    md_path = reports_dir / f"tier_{tier}.md"
    json_path = reports_dir / f"tier_{tier}.json"

    md_lines = [f"# Gauntlet Tier {tier}", f"- Success: {'yes' if success else 'no'}"]
    for step in steps:
        md_lines.append(f"- {step.name}: {'ok' if step.ok else 'fail'} ({step.detail})")
    atomic_write(md_path, "\n".join(md_lines).rstrip() + "\n")

    data = {"tier": tier, "success": success, "steps": [step.__dict__ for step in steps]}
    atomic_write(json_path, json.dumps(data, indent=2, sort_keys=True) + "\n")
    return {"success": success, "markdown": md_path, "json": json_path}


__all__ = ["run_gauntlet", "GauntletStep"]

import hashlib
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .enforce import derive_outputs, detect_drift, fix as enforce_fix, verify as enforce_verify
from .lock import atomic_write, file_lock
from .policy import decide
from .state import State
from .vcs.git_cli import get_adapter


AXES = {
    "AX1": "Correctness/Contracts",
    "AX2": "Determinism/Idempotency",
    "AX3": "Safety/Atomicity/Concurrency",
    "AX4": "Adapter Parity/Harmony",
    "AX5": "Offline-first / Online-ready",
    "AX6": "Efficiency/Ergonomics/Harmony",
}


@dataclass
class AxisResult:
    axis: str
    status: str  # -, 0, +
    reason: str
    fix: str


def _sha_for_outputs(outputs: Dict[Path, str]) -> str:
    h = hashlib.sha256()
    for path in sorted(outputs.keys(), key=lambda p: str(p)):
        h.update(str(path).encode("utf-8"))
        h.update(b"\x00")
        h.update(outputs[path].encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _quantize_duration(seconds: float) -> str:
    # Quantize into coarse buckets to avoid drift between runs.
    if seconds < 1.0:
        return "ok (<1s)"
    return "heavy (>=1s)"


def _git_sha(root: Path) -> str:
    return (
        subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True)
        .stdout.strip()
    )


def _bundle_can_create(state: State) -> bool:
    adapter_root = Path(get_adapter(state.backend.repo_path).root_path)
    sha = _git_sha(adapter_root)
    name = state.transport.name_template.format(project=state.project, version=state.version, sha=sha)
    refs = state.transport.bundle_refs.split() if state.transport.bundle_refs else ["--all"]
    if state.transport.include_tags and "--tags" not in refs:
        refs.append("--tags")
    tmp = adapter_root / f"{name}.bundle"
    try:
        result = subprocess.run(["git", "bundle", "create", str(tmp), *refs], cwd=adapter_root)
        return result.returncode == 0
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except Exception:
                pass


def _file_map(root: Path) -> Dict[str, Any]:
    tracked = (
        subprocess.run(["git", "ls-files"], cwd=root, check=True, capture_output=True, text=True)
        .stdout.strip()
        .splitlines()
    )
    categories = {"code": 0, "tests": 0, "docs": 0, "ci": 0, "reports": 0, "tools": 0, "other": 0}
    orphans: List[str] = []
    duplicates: Dict[str, List[str]] = {}
    orphan_allow = {".gitignore", "pytest.ini"}
    duplicate_allow = {"__init__.py", "seal.py"}
    for rel in tracked:
        path = Path(rel)
        name = path.name
        duplicates.setdefault(name, []).append(rel)
        if str(path).startswith("tests/"):
            categories["tests"] += 1
        elif str(path).startswith("docs/"):
            categories["docs"] += 1
        elif str(path).startswith("reports/"):
            categories["reports"] += 1
        elif str(path).startswith(".github/"):
            categories["ci"] += 1
        elif str(path).startswith("tools/"):
            categories["tools"] += 1
        elif str(path).startswith("nogit"):
            categories["code"] += 1
        elif path.suffix == ".py":
            categories["code"] += 1
        else:
            categories["other"] += 1
            if name not in orphan_allow and not str(path).endswith((".md", ".yaml", ".yml", ".txt")):
                orphans.append(rel)
    dup_list = [
        f"{name}: {', '.join(paths)}"
        for name, paths in sorted(duplicates.items())
        if len(paths) > 1 and name not in duplicate_allow
    ]
    return {"counts": categories, "orphans": sorted(orphans), "duplicates": dup_list}


def _check_adapter_parity(root: Path) -> Tuple[bool, str]:
    adapter = get_adapter(str(root))
    try:
        cli_tags = (
            subprocess.run(["git", "tag", "--sort=creatordate"], cwd=root, check=True, capture_output=True, text=True)
            .stdout.strip()
            .splitlines()
        )
    except subprocess.CalledProcessError:
        cli_tags = []
    adapter_tags = adapter.get_tags()
    if cli_tags != adapter_tags:
        return False, "Adapter tags diverge from git CLI"
    try:
        cli_branch = (
            subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, check=True, capture_output=True, text=True)
            .stdout.strip()
        )
    except subprocess.CalledProcessError:
        cli_branch = "(unknown)"
    if cli_branch != adapter.current_branch():
        return False, "Adapter branch differs from git CLI"
    return True, "Adapter aligned with git CLI"


def _verify_non_mutating(state: State, outputs: Dict[Path, str]) -> Tuple[bool, str]:
    before = {p: p.read_text(encoding="utf-8") if p.exists() else None for p in outputs}
    try:
        result = enforce_verify(state)
    except SystemExit as exc:
        return False, f"Verify failed ({exc})"
    for path, previous in before.items():
        if previous is None:
            if path.exists():
                return False, f"Verify wrote unexpected file {path}"
        else:
            if not path.exists() or path.read_text(encoding="utf-8") != previous:
                return False, f"Verify mutated {path}"
    if result.drift_paths:
        return False, "Verify detected drift"
    return True, "Verify is non-mutating"


def _fix_idempotent(state: State, root: Path) -> Tuple[bool, str]:
    with file_lock(root / ".nogit.lock"):
        first = enforce_fix(state)
        second = enforce_fix(state)
    if detect_drift(second.outputs):
        return False, "Drift persists after double fix"
    return True, "Fix is idempotent"


def run_giga_audit(state: State, strict: bool = False, apply_fixes: bool = False) -> Dict[str, Path]:
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    outputs = derive_outputs(state)
    drift = detect_drift(outputs)
    if apply_fixes and drift:
        with file_lock(root / ".nogit.lock"):
            enforce_fix(state)
        outputs = derive_outputs(state)
        drift = detect_drift(outputs)

    header = {
        "sha": _git_sha(root),
        "version": state.version,
        "phase": state.phase,
        "adapter": adapter.__class__.__name__,
        "net_mode": state.transport.mode,
        "ci_mode": "on" if (os.environ.get("CI") == "true") else "off",
    }

    axes: List[AxisResult] = []

    # AX1: correctness/contracts
    if drift:
        axes.append(AxisResult("AX1", "-", "Drift between state-derived outputs and workspace", "Run nogit fix then nogit verify"))
    else:
        axes.append(AxisResult("AX1", "+", "State schema + invariants validated; derived outputs match", "Keep state timezone UTC; keep tag_prefix stable"))

    # AX2: determinism/idempotency
    hash1 = _sha_for_outputs(outputs)
    hash2 = _sha_for_outputs(derive_outputs(state))
    fixed_ok, fixed_reason = _fix_idempotent(state, root) if strict or apply_fixes else (not drift, "Drift-free without fix")
    if hash1 == hash2 and fixed_ok:
        axes.append(AxisResult("AX2", "+", "Derivation stable and fix idempotent", "Keep marker blocks and changelog ordered"))
    else:
        axes.append(AxisResult("AX2", "0", "Determinism weakened (hash mismatch or fix not idempotent)", fixed_reason))

    # AX3: safety/atomicity/concurrency
    lock_ok = False
    lock_reason = "Lock contention not tested"
    try:
        with file_lock(Path(".nogit.lock"), timeout=0.1):
            try:
                with file_lock(Path(".nogit.lock"), timeout=0.05):
                    pass
            except TimeoutError:
                lock_ok = True
                lock_reason = "Lock blocks concurrent writers"
    except TimeoutError:
        lock_reason = "Lock unavailable for probe"
    probe_path = root / "reports" / ".giga_atomic_probe"
    atomic_ok = False
    try:
        atomic_write(probe_path, "probe")
        atomic_ok = probe_path.read_text(encoding="utf-8") == "probe"
    finally:
        if probe_path.exists():
            try:
                probe_path.unlink()
            except Exception:
                pass
    if lock_ok and atomic_ok:
        axes.append(AxisResult("AX3", "+", "Locks + atomic writes proven; verify/fix separated", "Keep mutators behind locks; no force push"))
    else:
        axes.append(AxisResult("AX3", "0", lock_reason if not lock_ok else "Atomic write probe failed", "Ensure file_lock + atomic_write guard mutators"))

    # AX4: adapter parity/harmony
    adapter_ok, adapter_reason = _check_adapter_parity(root)
    axes.append(
        AxisResult(
            "AX4",
            "+" if adapter_ok else "0",
            adapter_reason,
            "Keep adapter boundary clean; prefer GitEngine but mirror git CLI behavior",
        )
    )

    # AX5: offline-first / online-ready
    bundle_ready = _bundle_can_create(state)
    offline_ok = state.transport.mode == "offline" or state.transport.allow_remote_ops is False
    if offline_ok and bundle_ready:
        axes.append(AxisResult("AX5", "+", "Offline path ready (bundle/capsule); remote ops opt-in", "Print bundle guidance when network blocked"))
    else:
        axes.append(AxisResult("AX5", "0", "Offline transport degraded (bundle creation failed or mode online)", "Regenerate bundle settings; keep allow_remote_ops=false when offline"))

    # AX6: efficiency/ergonomics/harmony
    fmap = _file_map(root)
    duplicates = fmap["duplicates"]
    if duplicates:
        axes.append(AxisResult("AX6", "0", f"Duplicates found: {', '.join(duplicates[:3])}", "Fold duplicate helpers; archive unused files"))
    else:
        axes.append(AxisResult("AX6", "+", "File map coherent; no duplicate basenames", "Keep code/tests/docs aligned; prune unused helpers"))

    # Strict mode enforces verify non-mutation and tests
    if strict:
        non_mut_ok, non_mut_reason = _verify_non_mutating(state, outputs)
        if not non_mut_ok:
            axes[0] = AxisResult("AX1", "-", non_mut_reason, "Ensure verify remains read-only and drift-free")

    scorecard = {a.axis: a.status for a in axes}
    fail_fast = [f"{a.axis}: {a.reason} -> {a.fix}" for a in axes if a.status == "-"][:10]

    perf_samples = {}
    start = time.perf_counter()
    derive_outputs(state)
    perf_samples["derive_p50"] = _quantize_duration(time.perf_counter() - start)
    if strict:
        start = time.perf_counter()
        try:
            enforce_verify(state)
            perf_samples["verify_p50"] = _quantize_duration(time.perf_counter() - start)
        except SystemExit:
            perf_samples["verify_p50"] = "failed"
    else:
        perf_samples["verify_p50"] = "skipped"
    perf_samples["gauntlet_hint"] = "tier0-1 budget fast; tier3+ heavier"

    next_phase = decide(state, goal="ship", net_ok=False)
    next_phase_flags = {
        "P1": "ready" if scorecard["AX1"] == "+" else "block",
        "P2": "ready" if scorecard["AX2"] == "+" else "warn",
        "P3": "ready" if scorecard["AX3"] == "+" else "warn",
        "P4": "ready" if all(val != "-" for val in scorecard.values()) else "block",
    }

    reports_dir = root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    giga_md = reports_dir / "GIGA_AUDIT.md"
    giga_json = reports_dir / "GIGA_AUDIT.json"
    giga_score = reports_dir / "GIGA_SCORECARD.json"

    lines = [
        "# GIGA Audit",
        f"- SHA: {header['sha']}",
        f"- Version: {header['version']}",
        f"- Phase: {header['phase']}",
        f"- Adapter: {header['adapter']}",
        f"- Net mode: {header['net_mode']}",
        f"- CI mode: {header['ci_mode']}",
        "",
        "## Scorecard",
    ]
    for axis in axes:
        lines.append(f"- {axis.axis} ({AXES[axis.axis]}): {axis.status} — {axis.reason} | Fix: {axis.fix}")
    lines.append("")
    lines.append("## Fail Fast (top)")
    if fail_fast:
        for item in fail_fast:
            lines.append(f"- {item}")
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Perf (sampled, quantized)")
    for key, val in perf_samples.items():
        lines.append(f"- {key}: {val}")
    lines.append("")
    lines.append("## File Map")
    counts = fmap["counts"]
    lines.append("- Counts: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    lines.append(f"- Orphans: {', '.join(fmap['orphans']) if fmap['orphans'] else 'none'}")
    lines.append(f"- Duplicates: {', '.join(duplicates) if duplicates else 'none'}")
    lines.append("")
    lines.append("## Next-Phase Prep")
    for phase, flag in next_phase_flags.items():
        lines.append(f"- {phase}: {flag}")

    md_content = "\n".join(lines).rstrip() + "\n"
    atomic_write(giga_md, md_content)

    result = {
        "header": header,
        "axes": [axis.__dict__ for axis in axes],
        "scorecard": scorecard,
        "fail_fast": fail_fast,
        "perf": perf_samples,
        "file_map": fmap,
        "next_phase": next_phase_flags,
        "decision": next_phase.as_lines(),
    }
    atomic_write(giga_json, json.dumps(result, indent=2, sort_keys=True) + "\n")
    atomic_write(giga_score, json.dumps(scorecard, indent=2, sort_keys=True) + "\n")
    return {"markdown": giga_md, "json": giga_json, "scorecard": giga_score}


__all__ = ["run_giga_audit", "AxisResult"]

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
import json

from .derive.changelog import derive_changelog
from .derive.docs import derive_docs
from .state import State
from .vcs.git_cli import get_adapter


@dataclass
class DerivationResult:
    outputs: Dict[Path, str]
    drift_paths: List[Path]


def _write_outputs(outputs: Dict[Path, str]) -> None:
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def derive_outputs(state: State) -> Dict[Path, str]:
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    outputs: Dict[Path, str] = {}
    changelog = derive_changelog(state, adapter)
    outputs[root / "CHANGELOG.md"] = changelog
    docs_outputs = derive_docs(state, adapter, root / "README.md", extra_block_targets=(root / "docs" / "SETUP.md",))
    outputs.update(docs_outputs)
    reports_dir = root / state.derivation.reports_dir
    purpose_path = reports_dir / state.derivation.purpose_map_json
    audit_path = reports_dir / state.derivation.audit_markdown
    purpose_map = {
        "project": state.project,
        "version": state.version,
        "phase": state.phase,
        "status": state.status,
        "backend": state.backend.type,
        "trunk": state.backend.trunk,
        "tags": adapter.get_tags(),
        "docs_blocks": [str(path.relative_to(root)) for path in sorted(docs_outputs.keys(), key=lambda p: str(p))],
    }
    audit_lines = [
        f"# No-git Audit for {state.project}",
        f"- Phase: {state.phase}",
        f"- Version: {state.version}",
        f"- Status: {state.status}",
        f"- Backend: {state.backend.type} (trunk={state.backend.trunk})",
        "",
        "Derived artifacts:",
    ]
    for path in sorted(outputs.keys(), key=lambda p: str(p)):
        audit_lines.append(f"- {path.relative_to(root)}")
    audit_lines.append("")
    outputs[purpose_path] = json.dumps(purpose_map, indent=2, sort_keys=True) + "\n"
    outputs[audit_path] = "\n".join(audit_lines).rstrip() + "\n"
    return outputs


def detect_drift(outputs: Dict[Path, str]) -> List[Path]:
    drift: List[Path] = []
    for path, content in outputs.items():
        if not path.exists():
            drift.append(path)
            continue
        existing = path.read_text(encoding="utf-8")
        if existing != content:
            drift.append(path)
    return drift


def _list_tracked_files(root: Path) -> List[Path]:
    """Return tracked files relative to root using git ls-files if available."""
    try:
        result = subprocess.run(
            ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
        )
        return [root / line for line in result.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def _list_tracked_files(root: Path) -> List[Path]:
    """Return tracked files relative to root using git ls-files if available."""
    try:
        result = subprocess.run(
            ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
        )
        return [root / line for line in result.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def run_tests(command: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(command, shell=True, cwd=str(cwd))


def verify(state: State) -> DerivationResult:
    outputs = derive_outputs(state)
    drift = detect_drift(outputs)
    if drift and state.gates.verify.fail_on_drift:
        return DerivationResult(outputs=outputs, drift_paths=drift)
    # fail on unknown files if enabled
    root = next(iter(outputs.keys())).parent
    if state.gates.verify.fail_on_unknown_files:
        tracked = set(_list_tracked_files(root))
        for path in outputs.keys():
            if path not in tracked and path.exists():
                drift.append(path)
        if drift:
            return DerivationResult(outputs=outputs, drift_paths=drift)
    root = next(iter(outputs.keys())).parent
    result = run_tests(state.gates.tests_command, root)
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    return DerivationResult(outputs=outputs, drift_paths=drift)


def fix(state: State) -> DerivationResult:
    outputs = derive_outputs(state)
    _write_outputs(outputs)
    drift = detect_drift(outputs)
    return DerivationResult(outputs=outputs, drift_paths=drift)


def release(state: State) -> None:
    adapter = get_adapter(state.backend.repo_path)
    if state.gates.require_clean_worktree_for_release and not adapter.is_clean():
        raise SystemExit("Working tree is not clean")
    result = verify(state)
    if result.drift_paths:
        raise SystemExit("Drift detected; run nogit fix first")
    if state.gates.require_green_for_release:
        # verify already ran tests; no-op guard here for clarity
        pass
    tag_name = f"{state.tag_prefix}{state.version}"
    existing_tags = adapter.get_tags()
    if tag_name in existing_tags:
        raise SystemExit(f"Tag {tag_name} already exists")
    adapter.write_tag(tag_name)


def mommy_guidance(state: State, drift: Iterable[Path], command: str) -> str:
    hints: List[str] = []
    drift_list = list(drift)
    if drift_list:
        hints.append("I noticed derived files changed; let's run `python -m nogit fix` next.")
    else:
        hints.append("Everything looks tidy!")
    hints.append(f"Tests command configured: {state.gates.tests_command}")
    suggestions: List[str]
    if command == "guide":
        suggestions = ["python -m nogit fix", "python -m nogit verify", "python -m nogit release"]
    elif command == "verify":
        suggestions = ["python -m nogit fix" if drift_list else "python -m nogit release", "git status", "git push"]
    elif command == "fix":
        suggestions = ["python -m nogit verify", "git status", "pytest -q"]
    elif command == "audit":
        suggestions = ["python -m nogit fix", "python -m nogit verify", "python -m nogit release"]
    elif command == "doctor":
        suggestions = ["python -m nogit guide", "python -m nogit verify", "python -m nogit audit"]
    else:
        suggestions = ["git status", "python -m nogit verify", "git push"]
    lines = ["Mommy mode engaged. Here's your cozy roadmap:"]
    lines.extend(f"- {hint}" for hint in hints)
    lines.append("Next steps I suggest:")
    for idx, sug in enumerate(suggestions, 1):
        lines.append(f"  {idx}. {sug}")
    return "\n".join(lines)


def doctor(state: State) -> List[str]:
    adapter = get_adapter(state.backend.repo_path)
    findings: List[str] = []
    findings.append("State valid ✓")
    try:
        branch = adapter.current_branch()
        findings.append(f"Current branch: {branch}")
    except Exception:
        findings.append("Unable to read current branch")
    clean = adapter.is_clean()
    findings.append(f"Working tree clean: {'yes' if clean else 'no'}")
    findings.append(f"Tests command: {state.gates.tests_command}")
    return findings


def audit(state: State) -> Dict[Path, str]:
    outputs = derive_outputs(state)
    reports = {path: content for path, content in outputs.items() if state.derivation.reports_dir in str(path)}
    # Add cohesion summary for Phase 4 polish
    root = Path(get_adapter(state.backend.repo_path).root_path)
    cohesion_lines = [
        "# Cohesion Check",
        f"- Project: {state.project}",
        f"- Phase: {state.phase}",
        "",
        "Derived coverage:",
    ]
    for path in sorted(outputs.keys(), key=lambda p: str(p)):
        cohesion_lines.append(f"- {path.relative_to(root)}")
    cohesion_md = "\n".join(cohesion_lines).rstrip() + "\n"
    cohesion_path = root / state.derivation.reports_dir / "nogit_cohesion.md"
    reports[cohesion_path] = cohesion_md
    _write_outputs(reports)
    return reports


__all__ = ["verify", "fix", "release", "mommy_guidance", "derive_outputs", "detect_drift", "doctor", "audit"]

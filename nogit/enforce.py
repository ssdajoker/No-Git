import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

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


def run_tests(command: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(command, shell=True, cwd=str(cwd))


def verify(state: State) -> DerivationResult:
    outputs = derive_outputs(state)
    drift = detect_drift(outputs)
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
    if not adapter.is_clean():
        raise SystemExit("Working tree is not clean")
    result = verify(state)
    if result.drift_paths:
        raise SystemExit("Drift detected; run nogit fix first")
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
    else:
        suggestions = ["git status", "python -m nogit verify", "git push"]
    lines = ["Mommy mode engaged. Here's your cozy roadmap:"]
    lines.extend(f"- {hint}" for hint in hints)
    lines.append("Next steps I suggest:")
    for idx, sug in enumerate(suggestions, 1):
        lines.append(f"  {idx}. {sug}")
    return "\n".join(lines)


__all__ = ["verify", "fix", "release", "mommy_guidance", "derive_outputs", "detect_drift"]

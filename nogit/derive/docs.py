from pathlib import Path
from typing import Dict, Tuple

from ..state import State
from ..vcs.base import VCSAdapter
from .changelog import categorize_commit
from .markers import inject_markers


def _status_block(state: State, adapter: VCSAdapter) -> str:
    tags = adapter.get_tags()
    last_tag = tags[-1] if tags else "(none)"
    history = adapter.get_history(since_ref=last_tag if tags else None)
    ignore = state.derivation.ignore_types
    count = sum(1 for commit in history if categorize_commit(commit.message, ignore=ignore) is not None)
    lines = [
        f"Project: {state.project}",
        f"Version: {state.version}",
        f"Phase: {state.phase}",
        f"Status: {state.status}",
        f"Backend: {state.backend.type} (trunk={state.backend.trunk})",
        f"Last tag: {last_tag}",
        f"Unreleased commits: {count}",
    ]
    return "\n".join(f"- {line}" for line in lines)


def _quickstart_block(state: State) -> str:
    commands = [
        "python -m nogit fix",
        "python -m nogit verify",
        "python -m nogit release",
    ]
    lines = ["Run these in order:"] + [f"1. {cmd}" for cmd in commands]
    lines.append(f"Tests command: {state.gates.tests_command}")
    return "\n".join(lines)


def derive_docs(state: State, adapter: VCSAdapter, readme_path: Path, extra_block_targets: Tuple[Path, ...] = ()) -> Dict[Path, str]:
    blocks_by_file: Dict[Path, str] = {}
    status_content = _status_block(state, adapter)
    if not readme_path.exists():
        readme_path.parent.mkdir(parents=True, exist_ok=True)
        readme_path.write_text("# Project\n\n<!-- NOGIT:BEGIN Status Summary --><!-- NOGIT:END Status Summary -->\n", encoding="utf-8")
    existing = readme_path.read_text(encoding="utf-8")
    updated = inject_markers(existing, {"Status Summary": status_content})
    blocks_by_file[readme_path] = updated

    quickstart_content = _quickstart_block(state)
    for path in extra_block_targets:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("<!-- NOGIT:BEGIN CLI Quickstart --><!-- NOGIT:END CLI Quickstart -->\n", encoding="utf-8")
        text = path.read_text(encoding="utf-8")
        updated_text = inject_markers(text, {"CLI Quickstart": quickstart_content})
        blocks_by_file[path] = updated_text
    return blocks_by_file


__all__ = ["derive_docs"]

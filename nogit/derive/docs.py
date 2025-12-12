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
    count = sum(1 for commit in history if categorize_commit(commit.message, ignore=ignore, type_map=state.derivation.type_map) is not None)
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


def _command_index_block() -> str:
    commands = {
        "nogit guide": "Show phase rail position and next steps",
        "nogit doctor": "Check environment and state validity",
        "nogit audit": "Generate purpose map and audit report",
        "nogit fix": "Write derived artifacts",
        "nogit verify": "Check drift and run tests without writing",
        "nogit release": "Tag release after verify on clean tree",
    }
    lines = []
    for cmd, desc in commands.items():
        lines.append(f"- {cmd}: {desc}")
    return "\n".join(lines)


def _mommy_quickstart_block(state: State) -> str:
    steps = [
        "Take a breath—I'll guide you.",
        "Run `python -m nogit fix` to regenerate docs/changelog.",
        "Run `python -m nogit verify` to be sure everything matches.",
        "When green and clean, run `python -m nogit release`.",
    ]
    steps.append(f"Tests run with: {state.gates.tests_command}")
    return "\n".join(f"{idx}. {text}" for idx, text in enumerate(steps, 1))


def derive_docs(state: State, adapter: VCSAdapter, readme_path: Path, extra_block_targets: Tuple[Path, ...] = ()) -> Dict[Path, str]:
    blocks_by_file: Dict[Path, str] = {}
    status_content = _status_block(state, adapter)
    if not readme_path.exists():
        readme_path.parent.mkdir(parents=True, exist_ok=True)
        readme_path.write_text(
            "# Project\n\n<!-- NOGIT:BEGIN Status Summary --><!-- NOGIT:END Status Summary -->\n"
            "<!-- NOGIT:BEGIN Command Index --><!-- NOGIT:END Command Index -->\n"
            "<!-- NOGIT:BEGIN Mommy Quickstart --><!-- NOGIT:END Mommy Quickstart -->\n",
            encoding="utf-8",
        )
    existing = readme_path.read_text(encoding="utf-8")
    updated = inject_markers(
        existing,
        {
            "Status Summary": status_content,
            "Command Index": _command_index_block(),
            "Mommy Quickstart": _mommy_quickstart_block(state),
        },
    )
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

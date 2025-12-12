from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from ..state import State
from ..vcs.base import Commit, VCSAdapter

CATEGORIES = {
    "feat": "Added",
    "fix": "Fixed",
    "docs": "Changed",
    "refactor": "Changed",
    "perf": "Changed",
    "revert": "Removed",
    "chore": "Changed",
    "test": "Changed",
    "ci": "Changed",
}


def categorize_commit(message: str, ignore: Tuple[str, ...] = (), type_map: Dict[str, str] = CATEGORIES) -> Optional[Tuple[str, str]]:
    head = message.split("\n", 1)[0]
    if ":" in head:
        prefix, rest = head.split(":", 1)
        prefix = prefix.strip().lower()
        rest = rest.strip()
        if prefix in ignore:
            return None
        category = type_map.get(prefix, "Changed")
        return category, rest or head
    return "Changed", head.strip()


def _render_category(commits: List[Commit], ignore: Tuple[str, ...], type_map: Dict[str, str]) -> Dict[str, List[str]]:
    lines: List[str] = []
    categorized: Dict[str, List[str]] = {}
    for commit in commits:
        result = categorize_commit(commit.message, ignore=ignore, type_map=type_map)
        if result is None:
            continue
        category, msg = result
        categorized.setdefault(category, []).append(msg)
    return categorized


def _section_header(title: str, date: Optional[datetime]) -> str:
    if date:
        dt = date.astimezone(timezone.utc)
        return f"## [{title}] - {dt.date().isoformat()}"
    return f"## [{title}]"


def derive_changelog(state: State, adapter: VCSAdapter) -> str:
    ignore = state.derivation.ignore_types
    section_order = state.derivation.section_order
    type_map = state.derivation.type_map
    lines: List[str] = [
        "# Changelog",
        "All notable changes to this project will be documented in this file.",
        "",
    ]

    tags = adapter.get_tags()
    last_tag = tags[-1] if tags else None
    unreleased_commits = adapter.get_history(since_ref=last_tag if last_tag else None)
    unreleased_commits = sorted(unreleased_commits, key=lambda c: c.timestamp)
    lines.append(_section_header("Unreleased", None))
    if unreleased_commits:
        categorized = _render_category(unreleased_commits, ignore, type_map)
        for category in section_order:
            if category in categorized:
                lines.append(f"### {category}")
                for msg in categorized[category]:
                    lines.append(f"- {msg}")
                lines.append("")
    else:
        lines.append("(no changes)")
        lines.append("")

    tag_sections: List[Tuple[str, List[Commit], Optional[datetime]]] = []
    for idx, tag in enumerate(tags):
        prev = tags[idx - 1] if idx > 0 else None
        commits = adapter.get_history(since_ref=prev, until_ref=tag)
        commits = sorted(commits, key=lambda c: c.timestamp)
        tag_commit = adapter.get_history(limit=1, until_ref=tag)
        tag_date = tag_commit[0].timestamp if tag_commit else None
        tag_sections.append((tag, commits, tag_date))

    for tag, commits, tag_date in reversed(tag_sections):
        lines.append(_section_header(tag, tag_date))
        if commits:
            categorized = _render_category(commits, ignore, type_map)
            for category in section_order:
                if category in categorized:
                    lines.append(f"### {category}")
                    for msg in categorized[category]:
                        lines.append(f"- {msg}")
                    lines.append("")
        else:
            lines.append("(no changes)")
            lines.append("")

    content = "\n".join(lines).rstrip() + "\n"
    return content


__all__ = ["derive_changelog", "categorize_commit"]

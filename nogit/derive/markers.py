import re
from typing import Dict

MARKER_PATTERN = (
    r"<!--\s*NOGIT:BEGIN\s+(?P<name>[\w\s-]+)\s*-->"
    + r"(?P<body>.*?)"
    + r"<!--\s*NOGIT:END\s+(?P=name)\s*-->"
)


def render_block(name: str, content: str) -> str:
    return f"<!-- NOGIT:BEGIN {name} -->\n{content}\n<!-- NOGIT:END {name} -->"


def inject_markers(original: str, blocks: Dict[str, str]) -> str:
    def replace(match: re.Match) -> str:
        name = match.group("name").strip()
        if name not in blocks:
            return match.group(0)
        return render_block(name, blocks[name])

    pattern = re.compile(MARKER_PATTERN, re.DOTALL)
    updated = pattern.sub(replace, original)
    for name, content in blocks.items():
        if f"NOGIT:BEGIN {name}" not in updated:
            if updated and not updated.endswith("\n"):
                updated += "\n"
            updated += render_block(name, content)
            if not updated.endswith("\n"):
                updated += "\n"
    return updated

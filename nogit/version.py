from __future__ import annotations

import re
from importlib import metadata
from pathlib import Path
from typing import Optional

_SEMVER_LINE_RE = re.compile(
    r"^version\s*:\s*(?P<version>(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+].*)?)\s*$"
)


def _read_state_version(state_path: Path) -> Optional[str]:
    try:
        for line in state_path.read_text(encoding="utf-8").splitlines():
            match = _SEMVER_LINE_RE.match(line.strip())
            if match:
                return match.group("version")
    except OSError:
        return None
    return None


def _dist_version(dist_name: str) -> Optional[str]:
    try:
        return metadata.version(dist_name)
    except metadata.PackageNotFoundError:
        return None


def tool_version(dist_name: str = "nogit") -> str:
    """Return the installed tool version, preferring the repo's `nogit_state.yaml` when present."""
    repo_root = Path(__file__).resolve().parent.parent
    state_version = _read_state_version(repo_root / "nogit_state.yaml")
    if state_version:
        return state_version
    return _dist_version(dist_name) or "0.0.0"


__version__ = tool_version()

__all__ = ["__version__", "tool_version"]

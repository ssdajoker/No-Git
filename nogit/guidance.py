from pathlib import Path
from typing import Iterable, List

from .state import State


def format_guidance(state: State, command: str, drift: Iterable[Path] = (), tests_failed: bool = False, coverage_failed: bool = False, dirty: bool = False) -> str:
    drift_list = list(drift)
    lines: List[str] = []
    lines.append("Mommy mode engaged. Here's your cozy roadmap:")

    if tests_failed:
        lines.append("- Tests failed; fix them locally and rerun verify.")
    elif coverage_failed:
        lines.append("- Coverage is below the required minimum.")
    elif drift_list:
        lines.append("- Derived files changed; let's regenerate them.")
    else:
        lines.append("- Everything looks tidy!")

    if dirty:
        lines.append("- Your working tree is dirty; commit or stash changes.")

    lines.append(f"- Tests command configured: {state.gates.tests_command}")

    if command == "guide":
        suggestions = ["python -m nogit fix", "python -m nogit verify", "python -m nogit release"]
    elif command == "verify":
        if drift_list:
            suggestions = ["python -m nogit fix", "python -m nogit verify", "git status"]
        elif tests_failed or coverage_failed:
            suggestions = ["run tests locally", "python -m nogit verify", "git status"]
        else:
            suggestions = ["python -m nogit release", "git status", "git push"]
    elif command == "fix":
        suggestions = ["python -m nogit verify", "git status", "python -m nogit release"]
    elif command == "release":
        suggestions = ["git status", "python -m nogit verify", "git push"]
    elif command == "doctor":
        suggestions = ["python -m nogit guide", "python -m nogit verify", "python -m nogit audit"]
    elif command == "audit":
        suggestions = ["python -m nogit fix", "python -m nogit verify", "python -m nogit release"]
    else:
        suggestions = ["python -m nogit verify", "git status", "git push"]

    lines.append("Next steps I suggest:")
    for idx, sug in enumerate(suggestions, 1):
        lines.append(f"  {idx}. {sug}")
    return "\n".join(lines)


__all__ = ["format_guidance"]

from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Any

from .enforce import derive_outputs, detect_drift
from .state import State
from .vcs.git_cli import get_adapter


@dataclass
class PolicyDecision:
    goal: str
    drift: bool
    clean: bool
    net_ok: bool
    recommendations: List[str]
    allowed_ops: Dict[str, bool]

    def as_lines(self) -> List[str]:
        lines = [
            f"Goal: {self.goal}",
            f"- Drift: {'yes' if self.drift else 'no'}",
            f"- Clean tree: {'yes' if self.clean else 'no'}",
            f"- Network OK: {'yes' if self.net_ok else 'no'}",
        ]
        lines.append("Allowed ops:")
        for op, allowed in self.allowed_ops.items():
            lines.append(f"  - {op}: {'yes' if allowed else 'no'}")
        lines.append("Recommendations:")
        for rec in self.recommendations:
            lines.append(f"  - {rec}")
        return lines


def decide(state: State, goal: str = "ship", net_ok: bool = False) -> PolicyDecision:
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    outputs = derive_outputs(state)
    drift = bool(detect_drift(outputs))
    clean = adapter.is_clean()

    allowed_ops: Dict[str, bool] = {
        "push": state.transport.mode != "offline" or state.transport.allow_remote_ops,
        "handoff_bundle": True,
        "release": clean and not drift,
    }
    recommendations: List[str] = []
    if drift:
        recommendations.append("Run nogit fix then nogit verify")
    if not clean:
        recommendations.append("Clean working tree before release/push")
    if state.transport.mode == "offline" or not net_ok:
        recommendations.append("Create bundle via `nogit handoff bundle` or `nogit capsule build`")
    else:
        if goal == "ship":
            recommendations.append("Run `nogit release` then `nogit push`")
    if state.transport.require_signed_tags and goal == "ship":
        recommendations.append("Sign tags before trusting capsule/bundle")
    return PolicyDecision(goal=goal, drift=drift, clean=clean, net_ok=net_ok, recommendations=recommendations, allowed_ops=allowed_ops)


__all__ = ["decide", "PolicyDecision"]

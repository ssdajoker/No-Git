import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+].*)?$")


class StateValidationError(ValueError):
    pass


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise StateValidationError(message)


@dataclass
class BackendConfig:
    type: str
    trunk: str = "main"
    repo_path: Optional[str] = None

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "BackendConfig":
        _require(isinstance(data, dict), "backend must be a mapping")
        _require("type" in data, "backend.type is required")
        return BackendConfig(
            type=str(data["type"]),
            trunk=str(data.get("trunk", "main")),
            repo_path=data.get("repo_path"),
        )


@dataclass
class GatesConfig:
    tests_command: str
    require_green_for_release: bool = True

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "GatesConfig":
        _require(isinstance(data, dict), "gates must be a mapping")
        _require("tests_command" in data, "gates.tests_command is required")
        return GatesConfig(
            tests_command=str(data["tests_command"]),
            require_green_for_release=bool(data.get("require_green_for_release", True)),
        )


@dataclass
class DerivationConfig:
    tag_prefix: str = "v"
    ignore_types: tuple = field(default_factory=tuple)
    docs_blocks: Dict[str, str] = field(default_factory=dict)

    @staticmethod
    def from_dict(data: Optional[Dict[str, Any]]) -> "DerivationConfig":
        if data is None:
            data = {}
        _require(isinstance(data, dict), "derivation must be a mapping")
        ignore = data.get("ignore_types", [])
        _require(isinstance(ignore, (list, tuple)), "derivation.ignore_types must be list/tuple")
        docs_blocks = data.get("docs_blocks", {})
        _require(isinstance(docs_blocks, dict), "derivation.docs_blocks must be mapping")
        return DerivationConfig(
            tag_prefix=str(data.get("tag_prefix", "v")),
            ignore_types=tuple(ignore),
            docs_blocks=docs_blocks,
        )


@dataclass
class State:
    project: str
    lineage: str
    version: str
    phase: int
    status: str
    backend: BackendConfig
    gates: GatesConfig
    derivation: DerivationConfig = field(default_factory=DerivationConfig)

    @staticmethod
    def load(path: Path) -> "State":
        if not path.exists():
            raise StateValidationError(f"State file not found: {path}")
        with path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        return State.from_dict(data)

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "State":
        _require(isinstance(data, dict), "state must be a mapping")
        required = ["project", "lineage", "version", "phase", "status", "backend", "gates"]
        for key in required:
            _require(key in data, f"missing required field: {key}")
        project = str(data["project"])
        lineage = str(data["lineage"])
        version = str(data["version"])
        phase = data["phase"]
        status = str(data["status"])
        _require(bool(project.strip()), "project must be non-empty")
        _require(bool(lineage.strip()), "lineage must be non-empty")
        _require(bool(status.strip()), "status must be non-empty")
        _require(isinstance(phase, int) and phase >= 0, "phase must be non-negative integer")
        _require(SEMVER_RE.match(version) is not None, "version must be valid semver")
        backend = BackendConfig.from_dict(data["backend"])
        _require(backend.type == "git", "only git backend is supported")
        gates = GatesConfig.from_dict(data["gates"])
        derivation = DerivationConfig.from_dict(data.get("derivation"))
        return State(
            project=project,
            lineage=lineage,
            version=version,
            phase=phase,
            status=status,
            backend=backend,
            gates=gates,
            derivation=derivation,
        )

    @property
    def tag_prefix(self) -> str:
        return self.derivation.tag_prefix

    def summary_dict(self) -> Dict[str, Any]:
        return {
            "project": self.project,
            "lineage": self.lineage,
            "version": self.version,
            "phase": self.phase,
            "status": self.status,
            "backend": self.backend.type,
            "trunk": self.backend.trunk,
        }


__all__ = [
    "State",
    "StateValidationError",
]

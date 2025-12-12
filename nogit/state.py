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
    tag_prefix: str = "v"

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "BackendConfig":
        _require(isinstance(data, dict), "backend must be a mapping")
        _require("type" in data, "backend.type is required")
        return BackendConfig(
            type=str(data["type"]),
            trunk=str(data.get("trunk", "main")),
            repo_path=data.get("repo_path"),
            tag_prefix=str(data.get("tag_prefix", "v")),
        )


@dataclass
class VerifyRules:
    fail_on_drift: bool = True
    fail_on_unknown_files: bool = False
    allow_generated_changes_only_on_fix: bool = True

    @staticmethod
    def from_dict(data: Optional[Dict[str, Any]]) -> "VerifyRules":
        data = data or {}
        _require(isinstance(data, dict), "gates.verify must be a mapping")
        return VerifyRules(
            fail_on_drift=bool(data.get("fail_on_drift", True)),
            fail_on_unknown_files=bool(data.get("fail_on_unknown_files", False)),
            allow_generated_changes_only_on_fix=bool(data.get("allow_generated_changes_only_on_fix", True)),
        )


@dataclass
class GatesConfig:
    tests_command: str
    require_green_for_release: bool = True
    require_clean_worktree_for_release: bool = True
    verify: VerifyRules = field(default_factory=VerifyRules)
    coverage_min_percent: Optional[float] = None

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "GatesConfig":
        _require(isinstance(data, dict), "gates must be a mapping")
        _require("tests_command" in data, "gates.tests_command is required")
        coverage = data.get("coverage", {})
        _require(isinstance(coverage, dict) or coverage is None, "gates.coverage must be a mapping")
        coverage_min = None
        if coverage and coverage.get("enabled"):
            coverage_min = coverage.get("min_percent")
        verify = VerifyRules.from_dict(data.get("verify"))
        return GatesConfig(
            tests_command=str(data["tests_command"]),
            require_green_for_release=bool(data.get("require_green_for_release", True)),
            require_clean_worktree_for_release=bool(data.get("require_clean_worktree_for_release", True)),
            verify=verify,
            coverage_min_percent=float(coverage_min) if coverage_min is not None else None,
        )


@dataclass
class DerivationConfig:
    timezone: str = "UTC"
    ignore_types: tuple = field(default_factory=lambda: ("chore",))
    docs_blocks: Dict[str, str] = field(default_factory=dict)
    reports_dir: str = "reports"
    purpose_map_json: str = "nogit_purpose_map.json"
    audit_markdown: str = "nogit_audit.md"
    section_order: tuple = ("Added", "Changed", "Fixed", "Removed")
    type_map: Dict[str, str] = field(
        default_factory=lambda: {
            "feat": "Added",
            "fix": "Fixed",
            "docs": "Changed",
            "refactor": "Changed",
            "perf": "Changed",
            "test": "Changed",
            "ci": "Changed",
            "chore": "Changed",
            "revert": "Removed",
        }
    )

    @staticmethod
    def from_dict(data: Optional[Dict[str, Any]]) -> "DerivationConfig":
        if data is None:
            data = {}
        _require(isinstance(data, dict), "derivation must be a mapping")
        ignore = data.get("ignore_types", [])
        _require(isinstance(ignore, (list, tuple)), "derivation.ignore_types must be list/tuple")
        docs_blocks = data.get("docs_blocks", {})
        _require(isinstance(docs_blocks, dict), "derivation.docs_blocks must be mapping")
        section_order = data.get("section_order") or ["Added", "Changed", "Fixed", "Removed"]
        type_map = data.get("type_map") or None
        if type_map is not None:
            _require(isinstance(type_map, dict), "derivation.type_map must be mapping")
        return DerivationConfig(
            timezone=str(data.get("timezone", "UTC")),
            ignore_types=tuple(ignore),
            docs_blocks=docs_blocks,
            reports_dir=str(data.get("reports_dir", "reports")),
            purpose_map_json=str(data.get("purpose_map_json", "nogit_purpose_map.json")),
            audit_markdown=str(data.get("audit_markdown", "nogit_audit.md")),
            section_order=tuple(section_order),
            type_map=type_map or DerivationConfig().type_map,
    )


@dataclass
class TransportConfig:
    mode: str = "offline"
    preferred: str = "bundle"
    bundle_refs: str = "--all"
    include_tags: bool = True
    output_dir: str = "dist"
    name_template: str = "{project}-{version}-{sha}"
    handoff_instructions: bool = True
    allow_remote_ops: bool = False
    require_capsule_for_release: bool = True
    required_refs: str = "--all"
    require_signed_tags: bool = False

    @staticmethod
    def from_dict(data: Optional[Dict[str, Any]]) -> "TransportConfig":
        if data is None:
            data = {}
        _require(isinstance(data, dict), "transport must be a mapping")
        mode = data.get("mode", "offline")
        preferred = data.get("preferred", "bundle")
        bundle_refs = data.get("bundle_refs", "--all")
        include_tags = bool(data.get("include_tags", True))
        output_dir = data.get("output_dir", "dist")
        name_template = data.get("name_template", "{project}-{version}-{sha}")
        handoff_instructions = bool(data.get("handoff_instructions", True))
        allow_remote_ops = bool(data.get("allow_remote_ops", False))
        require_capsule_for_release = bool(data.get("require_capsule_for_release", True))
        required_refs = data.get("required_refs", "--all")
        require_signed_tags = bool(data.get("require_signed_tags", False))
        return TransportConfig(
            mode=str(mode),
            preferred=str(preferred),
            bundle_refs=str(bundle_refs),
            include_tags=include_tags,
            output_dir=str(output_dir),
            name_template=str(name_template),
            handoff_instructions=handoff_instructions,
            allow_remote_ops=allow_remote_ops,
            require_capsule_for_release=require_capsule_for_release,
            required_refs=str(required_refs),
            require_signed_tags=require_signed_tags,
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
    phase_rail: Dict[str, Any] = field(default_factory=dict)
    ux: Dict[str, Any] = field(default_factory=dict)
    transport: TransportConfig = field(default_factory=TransportConfig)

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
        _require(bool(backend.tag_prefix), "backend.tag_prefix must be non-empty")
        gates = GatesConfig.from_dict(data["gates"])
        derivation = DerivationConfig.from_dict(data.get("derivation"))
        transport = TransportConfig.from_dict(data.get("transport"))
        _require(derivation.timezone.upper() == "UTC", "derivation.timezone must be UTC")
        _require(set(derivation.section_order) >= set(derivation.type_map.values()), "section_order must include all type_map values")
        phase_rail = data.get("phase_rail") or {}
        ux = data.get("ux") or {}
        return State(
            project=project,
            lineage=lineage,
            version=version,
            phase=phase,
            status=status,
            backend=backend,
            gates=gates,
            derivation=derivation,
            phase_rail=phase_rail,
            ux=ux,
            transport=transport,
        )

    @property
    def tag_prefix(self) -> str:
        return self.backend.tag_prefix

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

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
import subprocess
import shlex

from .state import State
from .vcs.git_cli import get_adapter
from .derive.changelog import derive_changelog
from .derive.docs import derive_docs

SCHEMA_VERSION = "1.0.0"
SCHEMA_PATH = Path("docs/ci_event.schema.json")


@dataclass
class CiEvent:
    schema_version: str
    repo_root: str
    sha: str
    branch: str
    run_id: Optional[str]
    timestamp_utc: str
    test_command: str
    test_result: str
    drift: bool
    last_tag: str
    commits_ahead: int
    coverage_percent: Optional[float] = None
    artifact_checksums: Optional[list] = None

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_event(data: Dict[str, Any]) -> None:
    required = [
        "schema_version",
        "repo_root",
        "sha",
        "branch",
        "timestamp_utc",
        "test_command",
        "test_result",
        "drift",
        "last_tag",
        "commits_ahead",
    ]
    for key in required:
        if key not in data:
            raise ValueError(f"Missing field: {key}")
    if not isinstance(data.get("commits_ahead"), int):
        raise ValueError("commits_ahead must be int")
    if data.get("test_result") not in ("passed", "failed", "unknown"):
        raise ValueError("test_result must be passed|failed|unknown")


def emit_event(state: State, out: Path, run_id: Optional[str] = None) -> CiEvent:
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
    branch = adapter.current_branch()
    tags = adapter.get_tags()
    last_tag = tags[-1] if tags else "(none)"
    commits_ahead = len(adapter.get_history(since_ref=last_tag if tags else None))

    # drift check without mutation
    outputs: Dict[Path, str] = {}
    changelog = derive_changelog(state, adapter)
    outputs[root / "CHANGELOG.md"] = changelog
    docs_outputs = derive_docs(state, adapter, root / "README.md", extra_block_targets=(root / "docs" / "SETUP.md",))
    outputs.update(docs_outputs)
    drift = any((not p.exists()) or (p.read_text(encoding="utf-8") != content) for p, content in outputs.items())

    # run tests (non-shell)
    test_result = "unknown"
    cmd = shlex.split(state.gates.tests_command)
    result = subprocess.run(cmd, cwd=root)
    test_result = "passed" if result.returncode == 0 else "failed"

    coverage_percent = None
    cov_file = root / "coverage.xml"
    if cov_file.exists():
        try:
            import xml.etree.ElementTree as ET

            tree = ET.parse(cov_file)
            line_rate = float(tree.getroot().get("line-rate", "0.0"))
            coverage_percent = line_rate * 100.0
        except Exception:
            coverage_percent = None

    artifact_checksums = []
    dist_dir = root / "dist"
    if dist_dir.exists():
        for path in dist_dir.glob("*"):
            if path.suffix in {".bundle", ".json"}:
                try:
                    import hashlib

                    digest = hashlib.sha256(path.read_bytes()).hexdigest()
                    artifact_checksums.append({"path": str(path.relative_to(root)), "sha256": digest})
                except Exception:
                    continue

    event = CiEvent(
        schema_version=SCHEMA_VERSION,
        repo_root=str(root),
        sha=sha,
        branch=branch,
        run_id=run_id,
        timestamp_utc=_now_iso(),
        test_command=state.gates.tests_command,
        test_result=test_result,
        drift=drift,
        last_tag=last_tag,
        commits_ahead=commits_ahead,
        coverage_percent=coverage_percent,
    )
    data = event.to_dict()
    if artifact_checksums:
        data["artifact_checksums"] = artifact_checksums
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return event


def ingest_event(path: Path, history_dir: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    _validate_event(data)
    history_dir.mkdir(parents=True, exist_ok=True)
    sha = data["sha"]
    (history_dir / f"{sha}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    latest = history_dir.parent / "latest.json"
    latest.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def load_latest_event(history_dir: Path) -> Optional[Dict[str, Any]]:
    latest = history_dir.parent / "latest.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    return None

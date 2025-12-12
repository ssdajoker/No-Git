#!/usr/bin/env python3
"""
Optional helper to cache lightweight No-git status for prompt/help.
Does not write derived artifacts.
"""
import json
import time
from pathlib import Path
from typing import Dict, Any

from nogit.state import State
from nogit.enforce import derive_outputs, detect_drift
from nogit.vcs.git_cli import get_adapter


def build_cache(state_path: Path, cache_path: Path = Path(".nogit_cache.json")) -> Dict[str, Any]:
    existing = {}
    if cache_path.exists():
        try:
            existing = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
    state = State.load(state_path)
    adapter = get_adapter(state.backend.repo_path)
    root = Path(adapter.root_path)
    outputs = derive_outputs(state)
    drift = bool(detect_drift(outputs))
    tags = adapter.get_tags()
    last_tag = tags[-1] if tags else "(none)"
    commits_ahead = len(adapter.get_history(since_ref=last_tag if tags else None))
    ci_latest = Path("reports/ci/latest.json")
    last_ci_status = None
    if ci_latest.exists():
        try:
            last_ci_status = json.loads(ci_latest.read_text(encoding="utf-8"))
        except Exception:
            last_ci_status = None
    dirty = not adapter.is_clean()
    capsule_ready = (not drift) and (not dirty)
    data = {
        "phase": state.phase,
        "version": state.version,
        "last_tag": last_tag,
        "commits_ahead": commits_ahead,
        "drift_guess": drift,
        "last_ci_status": last_ci_status,
        "dirty_tree": dirty,
        "capsule_ready": capsule_ready,
        "net_ok": existing.get("net_ok"),
    }
    cache_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def watch(state_path: Path, interval: float = 5.0) -> None:
    last_mtime = 0.0
    while True:
        mtimes = []
        for path in [state_path, Path("README.md"), Path("CHANGELOG.md")]:
            if path.exists():
                mtimes.append(path.stat().st_mtime)
        reports_dir = Path("reports")
        if reports_dir.exists():
            for p in reports_dir.rglob("*"):
                if p.is_file():
                    mtimes.append(p.stat().st_mtime)
        current = max(mtimes) if mtimes else 0.0
        if current != last_mtime:
            build_cache(state_path)
            last_mtime = current
        time.sleep(interval)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="No-git cache helper (optional).")
    parser.add_argument("--state", default="nogit_state.yaml")
    parser.add_argument("--watch", action="store_true", help="Watch for changes and refresh cache.")
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args()
    state_path = Path(args.state)
    if args.watch:
        watch(state_path, args.interval)
    else:
        build_cache(state_path)


if __name__ == "__main__":
    main()

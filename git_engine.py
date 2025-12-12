"""
Lightweight Git engine used as a fallback adapter for No-git.
Provides minimal operations without external dependencies.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional


class GitEngineError(Exception):
    """Base exception for Git engine errors."""


@dataclass
class GitCommit:
    sha: str
    message: str
    timestamp: datetime


class GitEngine:
    """
    Minimal Git engine exposing the subset of methods No-git requires.
    Uses the git CLI under the hood to avoid heavy dependencies.
    """

    def __init__(self, root: Optional[str] = None):
        self.root = str(Path(root or ".").resolve())

    # internal helpers
    def _run(self, *args: str) -> str:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=self.root,
                check=True,
                capture_output=True,
                text=True,
            )
            return proc.stdout.strip()
        except subprocess.CalledProcessError as exc:
            raise GitEngineError(exc.stderr or str(exc)) from exc

    # public API expected by adapter
    def current_branch(self) -> str:
        return self._run("rev-parse", "--abbrev-ref", "HEAD")

    def is_clean(self) -> bool:
        try:
            status = self._run("status", "--porcelain", "--untracked-files=all")
        except GitEngineError:
            return False
        return status == ""

    def list_tags(self) -> List[str]:
        try:
            tags = self._run("tag", "--sort=creatordate")
        except GitEngineError:
            return []
        return [t for t in tags.splitlines() if t.strip()]

    def get_history(
        self,
        limit: Optional[int] = None,
        since_ref: Optional[str] = None,
        until_ref: Optional[str] = None,
    ) -> List[GitCommit]:
        args = ["log", "--no-show-signature", "--date=iso-strict", "--format=%H%x1f%ad%x1f%s"]
        range_arg = None
        if since_ref and until_ref:
            range_arg = f"{since_ref}..{until_ref}"
        elif since_ref:
            range_arg = f"{since_ref}..HEAD"
        elif until_ref:
            range_arg = until_ref
        if range_arg:
            args.append(range_arg)
        if limit:
            args.extend(["-n", str(limit)])
        try:
            output = self._run(*args)
        except GitEngineError:
            return []
        commits: List[GitCommit] = []
        if not output:
            return commits
        for line in output.splitlines():
            sha, datestr, message = line.split("\x1f", 2)
            ts = datetime.fromisoformat(datestr)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            commits.append(GitCommit(sha=sha, message=message, timestamp=ts.astimezone(timezone.utc)))
        return commits

    def get_file_content(self, path: str, ref: Optional[str] = None) -> str:
        target = path if ref is None else f"{ref}:{path}"
        try:
            return self._run("show", target)
        except GitEngineError:
            return ""

    def write_tag(self, name: str, ref: str = "HEAD") -> None:
        self._run("tag", name, ref)

    def diff(self, ref_a: str, ref_b: str) -> str:
        return self._run("diff", ref_a, ref_b)


__all__ = ["GitEngine", "GitCommit", "GitEngineError"]

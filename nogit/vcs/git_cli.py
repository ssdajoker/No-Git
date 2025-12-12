import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from .base import Commit, VCSAdapter


class GitCLIAdapter(VCSAdapter):
    def __init__(self, repo_path: Optional[str] = None) -> None:
        self.root_path = str(Path(repo_path or ".").resolve())

    def _run(self, *args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=self.root_path,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def current_branch(self) -> str:
        return self._run("rev-parse", "--abbrev-ref", "HEAD")

    def is_clean(self) -> bool:
        try:
            out = self._run("status", "--porcelain", "--untracked-files=all")
        except subprocess.CalledProcessError:
            return False
        return out == ""

    def get_tags(self) -> List[str]:
        out = self._run("tag", "--sort=creatordate")
        if not out:
            return []
        return [line.strip() for line in out.splitlines() if line.strip()]

    def get_history(
        self, limit: Optional[int] = None, since_ref: Optional[str] = None, until_ref: Optional[str] = None
    ) -> List[Commit]:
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
            out = self._run(*args)
        except subprocess.CalledProcessError:
            return []
        commits: List[Commit] = []
        if not out:
            return commits
        for line in out.splitlines():
            parts = line.split("\x1f")
            if len(parts) != 3:
                continue
            sha, datestr, msg = parts
            ts = datetime.fromisoformat(datestr)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            commits.append(Commit(sha=sha, message=msg, timestamp=ts.astimezone(timezone.utc)))
        return commits

    def get_file(self, path: str, ref: Optional[str] = None) -> str:
        target = path if ref is None else f"{ref}:{path}"
        try:
            return self._run("show", target)
        except subprocess.CalledProcessError:
            return ""

    def write_tag(self, name: str, ref: str = "HEAD") -> None:
        self._run("tag", name, ref)

    def diff(self, ref_a: str, ref_b: str) -> str:
        return self._run("diff", ref_a, ref_b)


def get_adapter(repo_path: Optional[str] = None) -> VCSAdapter:
    engine_cls = None

    # Prefer local lightweight engine if available
    try:
        from git_engine import GitEngine as LocalEngine  # type: ignore

        engine_cls = LocalEngine
    except Exception:
        engine_cls = None

    # Fall back to Solo Git engine if importable
    if engine_cls is None:
        try:
            from sologit.engines.git_engine import GitEngine as SoloGitEngine  # type: ignore

            engine_cls = SoloGitEngine
        except Exception:
            engine_cls = None

    if engine_cls is not None:
        class GitEngineAdapter(VCSAdapter):
            def __init__(self, engine):
                self.engine = engine
                self.root_path = getattr(engine, "root", repo_path or ".")

            def current_branch(self) -> str:
                return self.engine.current_branch()

            def is_clean(self) -> bool:
                return self.engine.is_clean()

            def get_tags(self) -> List[str]:
                return self.engine.list_tags()

            def get_history(
                self, limit: Optional[int] = None, since_ref: Optional[str] = None, until_ref: Optional[str] = None
            ) -> List[Commit]:
                history = self.engine.get_history(limit=limit, since_ref=since_ref, until_ref=until_ref)
                commits: List[Commit] = []
                for item in history:
                    ts = item.timestamp
                    if ts.tzinfo is None:
                        ts = ts.replace(tzinfo=timezone.utc)
                    commits.append(Commit(sha=item.sha, message=item.message, timestamp=ts))
                return commits

            def get_file(self, path: str, ref: Optional[str] = None) -> str:
                return self.engine.get_file_content(path, ref=ref)

            def write_tag(self, name: str, ref: str = "HEAD") -> None:
                self.engine.write_tag(name, ref=ref)

            def diff(self, ref_a: str, ref_b: str) -> str:
                return self.engine.diff(ref_a, ref_b)

        return GitEngineAdapter(engine_cls(root=repo_path))

    return GitCLIAdapter(repo_path)


__all__ = ["GitCLIAdapter", "get_adapter"]

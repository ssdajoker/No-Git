from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional


@dataclass
class Commit:
    sha: str
    message: str
    timestamp: datetime


class VCSAdapter:
    root_path: str

    def current_branch(self) -> str:
        raise NotImplementedError

    def is_clean(self) -> bool:
        raise NotImplementedError

    def get_tags(self) -> List[str]:
        raise NotImplementedError

    def get_history(
        self, limit: Optional[int] = None, since_ref: Optional[str] = None, until_ref: Optional[str] = None
    ) -> List[Commit]:
        raise NotImplementedError

    def get_file(self, path: str, ref: Optional[str] = None) -> str:
        raise NotImplementedError

    def write_tag(self, name: str, ref: str = "HEAD") -> None:
        raise NotImplementedError

    def diff(self, ref_a: str, ref_b: str) -> str:
        raise NotImplementedError


__all__ = ["Commit", "VCSAdapter"]

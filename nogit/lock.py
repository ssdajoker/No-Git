import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def file_lock(path: Path, timeout: float = 10.0, poll: float = 0.1) -> Iterator[None]:
    """
    Simple cross-platform lock using an atomic lock file creation.
    """
    start = time.time()
    path = Path(path)
    fd = None
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR)
            break
        except FileExistsError:
            if time.time() - start > timeout:
                raise TimeoutError(f"Unable to acquire lock: {path}")
            time.sleep(poll)
    try:
        yield
    finally:
        try:
            if fd is not None:
                os.close(fd)
            if path.exists():
                path.unlink()
        except Exception:
            # Best effort cleanup; do not mask underlying exceptions
            pass


__all__ = ["file_lock"]

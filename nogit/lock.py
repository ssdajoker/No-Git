import os
import time
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def atomic_write(path: Path, data: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".nogit_tmp_", dir=str(path.parent))
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.remove(tmp_name)
            except Exception:
                pass


@contextmanager
def file_lock(path: Path = Path(".nogit.lock"), timeout: float = 10.0, poll: float = 0.1) -> Iterator[None]:
    """
    Cross-platform lock using fcntl (Unix) or msvcrt (Windows).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = path.open("w+")
    start = time.time()

    if os.name == "nt":
        import msvcrt

        locked = False
        while not locked:
            try:
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
            except OSError:
                if time.time() - start > timeout:
                    raise TimeoutError(f"Another No-git command is writing files (lock: {path}).")
                time.sleep(poll)
        try:
            yield
        finally:
            try:
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            finally:
                lock_file.close()
    else:
        import fcntl

        locked = False
        while not locked:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except OSError:
                if time.time() - start > timeout:
                    raise TimeoutError(f"Another No-git command is writing files (lock: {path}).")
                time.sleep(poll)
        try:
            yield
        finally:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            finally:
                lock_file.close()


__all__ = ["file_lock", "atomic_write"]

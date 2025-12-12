import os
import time
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def atomic_write(path: Path, data: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.gettempdir()) / f".nogit_tmp_{os.getpid()}_{int(time.time() * 1000)}"
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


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

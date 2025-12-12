import multiprocessing
import time
from pathlib import Path

from nogit.lock import file_lock


def _hold_lock(path: str, seconds: float):
    with file_lock(Path(path), timeout=1.0):
        time.sleep(seconds)


def test_lock_contention_times_out(tmp_path: Path):
    lock_path = tmp_path / ".nogit.lock"
    proc = multiprocessing.Process(target=_hold_lock, args=(str(lock_path), 0.5))
    proc.start()
    time.sleep(0.1)
    start = time.time()
    timeout_hit = False
    try:
        with file_lock(lock_path, timeout=0.2):
            pass
    except TimeoutError:
        timeout_hit = True
    proc.join()
    assert timeout_hit
    assert (time.time() - start) < 1.0

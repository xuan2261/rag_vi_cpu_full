import os
import tempfile
import time
from pathlib import Path

def _write_text_atomic(path: Path, content: str) -> None:
    # Unique temp name in the SAME directory (so os.replace stays atomic on the
    # same filesystem). A fixed `.tmp` suffix let two threads writing the same
    # target clobber each other's temp file; mkstemp gives each a private name.
    path = Path(path)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=path.name + ".", suffix=".tmp"
    )
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        # On Windows two threads replacing the SAME target near-simultaneously
        # hit a transient sharing violation (PermissionError). Retry briefly —
        # the rename itself stays atomic; only the visibility window collides.
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.01)
        # fsync parent dir for durability of the rename (POSIX); skip on Windows
        if os.name == "posix":
            dir_fd = os.open(str(path.parent), os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    except Exception as e:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise e

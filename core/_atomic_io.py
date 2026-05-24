import os
import tempfile

def _write_text_atomic(path: str | os.PathLike, text: str, *, encoding: str = "utf-8") -> None:
    """Writes text to path atomically by writing to a temporary file in the same
    directory, syncing it, and then replacing the target file atomically.
    """
    path = os.fspath(path)
    parent_dir = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent_dir, exist_ok=True)
    
    # Use target parent dir to guarantee being on the same filesystem (so os.replace is atomic)
    tmp = tempfile.NamedTemporaryFile(dir=parent_dir, delete=False, mode="w", encoding=encoding)
    try:
        tmp.write(text)
        tmp.flush()
        os.fsync(tmp.fileno())
        tmp.close()
        
        os.replace(tmp.name, path)
        
        # Best effort fsync on parent directory for POSIX durability
        if os.name != "nt":
            try:
                fd = os.open(parent_dir, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except Exception:
                pass
    except Exception:
        tmp.close()
        try:
            os.unlink(tmp.name)
        except Exception:
            pass
        raise

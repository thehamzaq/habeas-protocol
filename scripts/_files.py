"""Shared file helpers for the data scripts."""
import json
import os
import tempfile
from pathlib import Path


def write_text_atomic(path, text):
    """Write via a temp file and os.replace, so an interrupted run never
    leaves a half-written file behind."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write_json_atomic(path, obj, *, indent=2, ensure_ascii=True, newline=False):
    write_text_atomic(
        path,
        json.dumps(obj, indent=indent, ensure_ascii=ensure_ascii) + ("\n" if newline else ""),
    )

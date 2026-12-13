"""Reading and writing Sovittu's own files: JSON that may be missing, and owner-only writes."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def write_private(path: Path, text: str) -> None:
    """Owner-only, written whole or not at all (a unique temporary name, so two
    writers never share one)."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default

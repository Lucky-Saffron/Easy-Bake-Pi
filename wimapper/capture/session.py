"""Session folders: one timestamped directory per walk, with a readable metadata file."""

import json
import os
import time
from pathlib import Path


def create_session(base_dir: str | Path) -> Path:
    """Create and return a new, unique ``session-YYYYmmdd-HHMMSS`` folder under ``base_dir``."""
    base = Path(base_dir)
    base.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    n = 0
    while True:
        name = f"session-{stamp}" + (f"-{n}" if n else "")
        try:
            path = base / name
            path.mkdir()  # fails if it exists, so two sessions never share a folder
            return path
        except FileExistsError:
            n += 1


def write_metadata(session_dir: str | Path, **fields) -> None:
    """Write ``fields`` as pretty-printed JSON to ``metadata.json`` in the session folder.

    Written to a temporary file and then renamed into place, so a power cut
    during the periodic rewrite can never leave a truncated ``metadata.json``.
    """
    final = Path(session_dir) / "metadata.json"
    tmp = final.with_name("metadata.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(fields, f, indent=2, sort_keys=True, default=str)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, final)

"""Run folders under `paths.runs_dir/<timestamp>/`: one folder per pipeline run.

`create()` makes the folder and remembers it; `save(name, obj)` writes into it; `load(run_id)`
reads `run.json` back into a `RunResult`. Folder names are `YYYYmmdd-HHMMSS`, with `-2`, `-3`
... added if two runs start in the same second.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.models import RunResult

__all__ = ["RUN_FILE", "RunStore"]

RUN_FILE = "run.json"


class RunStore:
    def __init__(self, runs_dir: Path):
        self._root = Path(runs_dir)
        self._current: Path | None = None

    @property
    def current_dir(self) -> Path:
        if self._current is None:
            raise RuntimeError("RunStore.create() has not been called")
        return self._current

    def create(self) -> str:
        """Make a new run folder and return its id."""
        self._root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        run_id, n = stamp, 1
        while True:
            try:
                (self._root / run_id).mkdir()
                break
            except FileExistsError:
                n += 1
                run_id = f"{stamp}-{n}"
        self._current = self._root / run_id
        return run_id

    def save(self, name: str, obj: Any) -> Path:
        """Write `obj` into the current run folder: text and bytes as they are, models and
        everything else as indented JSON."""
        path = self.current_dir / name
        if isinstance(obj, bytes):
            path.write_bytes(obj)
        elif isinstance(obj, str):
            path.write_text(obj, encoding="utf-8")
        elif isinstance(obj, BaseModel):
            path.write_text(obj.model_dump_json(indent=2), encoding="utf-8")
        else:
            path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def load(self, run_id: str) -> RunResult:
        path = self._root / run_id / RUN_FILE
        if not path.is_file():
            raise FileNotFoundError(
                f"no saved run '{run_id}' ({RUN_FILE} missing in {path.parent})"
            )
        return RunResult.model_validate_json(path.read_text(encoding="utf-8"))

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tensix_hang.errors import HangWorkbenchError


class RunStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path("out/receipts")

    def create_run_id(self) -> str:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
        return f"{stamp}-{uuid.uuid4().hex[:8]}"

    def run_dir(self, run_id: str) -> Path:
        return self.root / run_id

    def latest_run(self) -> Path:
        if not self.root.exists():
            raise HangWorkbenchError("No runs recorded yet")
        runs = sorted(self.root.iterdir(), key=lambda path: path.stat().st_mtime, reverse=True)
        if not runs:
            raise HangWorkbenchError("No runs recorded yet")
        return runs[0]

    def resolve_run(self, ref: str) -> Path:
        if ref == "latest":
            return self.latest_run()
        path = Path(ref)
        if path.exists():
            return path
        candidate = self.root / ref
        if candidate.exists():
            return candidate
        raise HangWorkbenchError(f"Run not found: {ref}")

    def write_json(self, run_id: str, name: str, payload: dict[str, Any]) -> Path:
        run_path = self.run_dir(run_id)
        run_path.mkdir(parents=True, exist_ok=True)
        target = run_path / name
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return target

    def read_json(self, run_dir: Path, name: str) -> dict[str, Any]:
        target = run_dir / name
        if not target.exists():
            raise HangWorkbenchError(f"Missing artifact: {target}")
        return json.loads(target.read_text(encoding="utf-8"))

    def copy_inputs(self, run_id: str, watcher_path: Path, triage_path: Path) -> None:
        run_path = self.run_dir(run_id)
        run_path.mkdir(parents=True, exist_ok=True)
        (run_path / "watcher.log").write_text(watcher_path.read_text(encoding="utf-8"), encoding="utf-8")
        (run_path / "triage.txt").write_text(triage_path.read_text(encoding="utf-8"), encoding="utf-8")

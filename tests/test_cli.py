from __future__ import annotations

import json
from pathlib import Path

from tensix_hang.cli import main


def test_cli_demo_pipeline(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["plan", "--demo", "deepseek-quad-mcast", "--json"]) == 0
    assert main(["run", "--demo", "deepseek-quad-mcast", "--json"]) == 0
    assert main(["doctor", "latest", "--json"]) == 0
    assert main(["report", "latest"]) == 0

    runs = sorted((tmp_path / "out/receipts").iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    assert runs
    doctor = json.loads((runs[0] / "doctor.json").read_text(encoding="utf-8"))
    assert doctor["root_blocker"]["kind"] == "cb_reserve_back"

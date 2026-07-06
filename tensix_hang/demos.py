from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import yaml

from tensix_hang.errors import HangWorkbenchError
from tensix_hang.models import PlanManifest


def package_root() -> Path:
    return Path(__file__).resolve().parents[1]


def fixtures_root() -> Path:
    return package_root() / "fixtures"


def resolve_demo(demo: str) -> Path:
    path = fixtures_root() / demo
    if not path.is_dir():
        available = sorted(child.name for child in fixtures_root().iterdir() if child.is_dir())
        raise HangWorkbenchError(
            f"Unknown demo {demo!r}. Available: {', '.join(available) or '(none)'}"
        )
    return path


def load_demo_manifest(demo_dir: Path) -> PlanManifest:
    manifest_path = demo_dir / "manifest.yaml"
    if not manifest_path.exists():
        raise HangWorkbenchError(f"Demo missing manifest.yaml: {demo_dir}")
    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    return PlanManifest(
        run_id="",
        demo=demo_dir.name,
        scenario=data["scenario"],
        watcher_path=str(demo_dir / data["watcher"]),
        triage_path=str(demo_dir / data["triage"]),
        reference_issue=data.get("reference_issue"),
        active_ops=list(data.get("active_ops", [])),
    )


def plan_from_paths(
    watcher_path: Path,
    triage_path: Path,
    scenario: str,
    run_id: str,
    demo: str | None = None,
) -> PlanManifest:
    if not watcher_path.exists():
        raise HangWorkbenchError(f"Watcher artifact not found: {watcher_path}")
    if not triage_path.exists():
        raise HangWorkbenchError(f"Triage artifact not found: {triage_path}")
    return PlanManifest(
        run_id=run_id,
        demo=demo,
        scenario=scenario,
        watcher_path=str(watcher_path),
        triage_path=str(triage_path),
    )


def plan_to_dict(plan: PlanManifest) -> dict:
    return asdict(plan)

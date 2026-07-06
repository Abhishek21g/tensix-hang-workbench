from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from tensix_hang.demos import load_demo_manifest, plan_from_paths, resolve_demo
from tensix_hang.models import PlanManifest
from tensix_hang.store import RunStore


def build_plan(
    *,
    demo: str | None = None,
    watcher: Path | None = None,
    triage: Path | None = None,
    scenario: str | None = None,
    store: RunStore | None = None,
) -> PlanManifest:
    run_store = store or RunStore()
    run_id = run_store.create_run_id()

    if demo:
        demo_dir = resolve_demo(demo)
        plan = load_demo_manifest(demo_dir)
        plan.run_id = run_id
        return plan

    if not watcher or not triage:
        raise ValueError("Provide --demo or both --watcher and --triage")

    return plan_from_paths(
        watcher_path=watcher,
        triage_path=triage,
        scenario=scenario or watcher.stem,
        run_id=run_id,
        demo=None,
    )


def plan_summary(plan: PlanManifest) -> dict:
    payload = asdict(plan)
    payload["watcher_exists"] = Path(plan.watcher_path).exists()
    payload["triage_exists"] = Path(plan.triage_path).exists()
    return payload

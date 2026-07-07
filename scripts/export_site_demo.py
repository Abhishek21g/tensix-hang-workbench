#!/usr/bin/env python3
"""Export demo receipt JSON for static site from bundled fixture."""

from __future__ import annotations

import json
from pathlib import Path

from tensix_hang.demos import load_demo_manifest, resolve_demo
from tensix_hang.doctor import diagnose_hang
from tensix_hang.graph import build_hang_graph
from tensix_hang.planner import build_plan
from tensix_hang.runner import execute_run
from tensix_hang.store import RunStore
from tensix_hang.triage import parse_triage_dump
from tensix_hang.watcher import parse_watcher_log


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    site_data = root / "site" / "data"
    site_data.mkdir(parents=True, exist_ok=True)

    demo = "deepseek-quad-mcast"
    demo_dir = resolve_demo(demo)
    plan = load_demo_manifest(demo_dir)
    watcher = parse_watcher_log((demo_dir / "watcher.log").read_text(encoding="utf-8"))
    triage, active_ops = parse_triage_dump((demo_dir / "triage.txt").read_text(encoding="utf-8"))
    if not active_ops:
        active_ops = plan.active_ops
    graph = build_hang_graph(watcher, triage, active_ops)
    doctor = diagnose_hang(watcher, triage, graph, active_ops)

    manifest = {
        "run_id": "demo-deepseek-quad-mcast",
        "demo": demo,
        "scenario": plan.scenario,
        "status": doctor.status,
        "core_count": len(watcher),
        "triage_patterns": len(triage),
        "graph_nodes": len(graph.nodes),
        "graph_edges": len(graph.edges),
        "reference_issue": plan.reference_issue,
    }

    site_data.joinpath("demo-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    site_data.joinpath("demo-doctor.json").write_text(
        json.dumps(
            {
                "status": doctor.status,
                "root_blocker": doctor.root_blocker.__dict__ if doctor.root_blocker else None,
                "findings": [f.__dict__ for f in doctor.findings],
                "recommendations": doctor.recommendations,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    site_data.joinpath("demo-graph.json").write_text(
        json.dumps(
            {
                "nodes": graph.nodes,
                "edges": [e.__dict__ for e in graph.edges],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote demo data to {site_data}")


if __name__ == "__main__":
    main()

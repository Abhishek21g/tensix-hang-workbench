from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from tensix_hang.demos import load_demo_manifest, resolve_demo
from tensix_hang.doctor import diagnose_hang
from tensix_hang.graph import build_hang_graph
from tensix_hang.models import PlanManifest, RunManifest
from tensix_hang.store import RunStore
from tensix_hang.triage import parse_triage_dump
from tensix_hang.watcher import parse_watcher_log, summarize_watcher


def execute_run(plan: PlanManifest, store: RunStore | None = None) -> Path:
    run_store = store or RunStore()
    watcher_path = Path(plan.watcher_path)
    triage_path = Path(plan.triage_path)

    cores = parse_watcher_log(watcher_path.read_text(encoding="utf-8"))
    triage_entries, active_ops = parse_triage_dump(triage_path.read_text(encoding="utf-8"))

    if plan.demo and not active_ops:
        demo_plan = load_demo_manifest(resolve_demo(plan.demo))
        active_ops = demo_plan.active_ops

    graph = build_hang_graph(cores, triage_entries, active_ops)
    doctor = diagnose_hang(cores, triage_entries, graph, active_ops)

    run_store.copy_inputs(plan.run_id, watcher_path, triage_path)
    run_store.write_json(plan.run_id, "plan.json", asdict(plan))
    run_store.write_json(
        plan.run_id,
        "watcher_summary.json",
        {"core_count": len(cores), "states": summarize_watcher(cores)},
    )
    run_store.write_json(
        plan.run_id,
        "triage.json",
        {
            "patterns": [asdict(entry) for entry in triage_entries],
            "active_ops": active_ops,
        },
    )
    run_store.write_json(
        plan.run_id,
        "graph.json",
        {
            "nodes": graph.nodes,
            "edges": [asdict(edge) for edge in graph.edges],
        },
    )
    run_store.write_json(plan.run_id, "doctor.json", asdict(doctor))
    run_store.write_json(
        plan.run_id,
        "manifest.json",
        asdict(
            RunManifest(
                run_id=plan.run_id,
                demo=plan.demo,
                scenario=plan.scenario,
                status=doctor.status,
                core_count=len(cores),
                triage_patterns=len(triage_entries),
                graph_nodes=len(graph.nodes),
                graph_edges=len(graph.edges),
            )
        ),
    )
    return run_store.run_dir(plan.run_id)

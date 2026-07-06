from __future__ import annotations

import json
from pathlib import Path

import pytest

from tensix_hang.demos import load_demo_manifest, resolve_demo
from tensix_hang.doctor import diagnose_hang
from tensix_hang.graph import build_hang_graph
from tensix_hang.models import CausalityEdge, CoreState, HangGraph, RiscState, TriageEntry
from tensix_hang.planner import build_plan
from tensix_hang.runner import execute_run
from tensix_hang.store import RunStore
from tensix_hang.triage import parse_triage_dump, top_triage_patterns
from tensix_hang.waypoints import decode_waypoint, dominant_waypoint
from tensix_hang.watcher import parse_watcher_log, summarize_watcher


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "deepseek-quad-mcast"


def test_decode_waypoint_cb_reserve() -> None:
    assert decode_waypoint("CRBW") == "cb_reserve_back"


def test_decode_waypoint_running() -> None:
    assert decode_waypoint("R") == "running"


def test_dominant_waypoint_prefers_blocking_state() -> None:
    assert dominant_waypoint(["R", "CRBW", "R"]) == "cb_reserve_back"


def test_parse_watcher_log_extracts_cores() -> None:
    text = (FIXTURE / "watcher.log").read_text(encoding="utf-8")
    cores = parse_watcher_log(text)
    assert len(cores) >= 8
    assert cores[0].x == 0 and cores[0].y == 0
    assert cores[0].riscs[0].semantic == "noc_semaphore_wait"


def test_summarize_watcher_counts_states() -> None:
    text = (FIXTURE / "watcher.log").read_text(encoding="utf-8")
    cores = parse_watcher_log(text)
    summary = summarize_watcher(cores)
    assert summary["cb_reserve_back"] >= 4
    assert summary["noc_semaphore_wait"] >= 2


def test_parse_triage_aggregate_patterns() -> None:
    text = (FIXTURE / "triage.txt").read_text(encoding="utf-8")
    entries, active_ops = parse_triage_dump(text)
    assert len(entries) == 3
    assert entries[0].count == 768
    assert "AllGatherAsyncDeviceOperation" in active_ops[0]


def test_parse_triage_detail_cores() -> None:
    text = (FIXTURE / "triage.txt").read_text(encoding="utf-8")
    entries, _ = parse_triage_dump(text)
    reader = next(entry for entry in entries if entry.symbol == "cb_reserve_back")
    assert reader.line == 119
    assert (1, 0) in reader.cores


def test_top_triage_patterns_orders_by_count() -> None:
    text = (FIXTURE / "triage.txt").read_text(encoding="utf-8")
    entries, _ = parse_triage_dump(text)
    top = top_triage_patterns(entries, limit=1)
    assert top[0].count == 768


def test_build_hang_graph_links_reader_to_writer() -> None:
    watcher = parse_watcher_log((FIXTURE / "watcher.log").read_text(encoding="utf-8"))
    triage, active_ops = parse_triage_dump((FIXTURE / "triage.txt").read_text(encoding="utf-8"))
    graph = build_hang_graph(watcher, triage, active_ops)
    relations = {edge.relation for edge in graph.edges}
    assert "blocks" in relations
    assert any(node["kind"] == "active_op" for node in graph.nodes)


def test_doctor_identifies_cb_root_blocker() -> None:
    watcher = parse_watcher_log((FIXTURE / "watcher.log").read_text(encoding="utf-8"))
    triage, active_ops = parse_triage_dump((FIXTURE / "triage.txt").read_text(encoding="utf-8"))
    graph = build_hang_graph(watcher, triage, active_ops)
    result = diagnose_hang(watcher, triage, graph, active_ops)
    assert result.status == "fail"
    assert result.root_blocker is not None
    assert result.root_blocker.kind == "cb_reserve_back"
    assert result.root_blocker.confidence >= 0.8


def test_doctor_emits_recommendations() -> None:
    watcher = parse_watcher_log((FIXTURE / "watcher.log").read_text(encoding="utf-8"))
    triage, active_ops = parse_triage_dump((FIXTURE / "triage.txt").read_text(encoding="utf-8"))
    graph = build_hang_graph(watcher, triage, active_ops)
    result = diagnose_hang(watcher, triage, graph, active_ops)
    assert any("mcast" in rec.lower() for rec in result.recommendations)


def test_build_plan_demo_manifest(tmp_path: Path) -> None:
    store = RunStore(root=tmp_path)
    plan = build_plan(demo="deepseek-quad-mcast", store=store)
    assert plan.demo == "deepseek-quad-mcast"
    assert plan.reference_issue is None or "44280" in (plan.reference_issue or "")


def test_execute_run_writes_receipts(tmp_path: Path) -> None:
    store = RunStore(root=tmp_path)
    plan = build_plan(demo="deepseek-quad-mcast", store=store)
    run_dir = execute_run(plan, store=store)
    assert (run_dir / "manifest.json").exists()
    assert (run_dir / "doctor.json").exists()
    assert (run_dir / "graph.json").exists()
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "fail"
    assert manifest["core_count"] >= 8


def test_load_demo_manifest_fields() -> None:
    manifest = load_demo_manifest(resolve_demo("deepseek-quad-mcast"))
    assert manifest.scenario.startswith("DeepSeek")
    assert len(manifest.active_ops) == 2


def test_detect_cycle_finds_loop() -> None:
    from tensix_hang.doctor import _detect_cycle

    edges = [
        CausalityEdge("a", "b", "blocks", "test"),
        CausalityEdge("b", "c", "blocks", "test"),
        CausalityEdge("c", "a", "blocks", "test"),
    ]
    cycle = _detect_cycle(edges)
    assert cycle is not None
    assert "a" in cycle


def test_watcher_rejects_empty_log() -> None:
    from tensix_hang.errors import ArtifactError

    with pytest.raises(ArtifactError):
        parse_watcher_log("no cores here")


def test_triage_rejects_empty_dump() -> None:
    from tensix_hang.errors import ArtifactError

    with pytest.raises(ArtifactError):
        parse_triage_dump("nothing useful")


def test_doctor_passes_when_no_patterns() -> None:
    cores = [CoreState(x=0, y=0, riscs=[RiscState(risc="BRISC", waypoints=["R"], semantic="running")])]
    triage = [
        TriageEntry(role="reader", count=1, file="foo.cpp", line=1, symbol="running"),
    ]
    graph = HangGraph()
    result = diagnose_hang(cores, triage, graph, [])
    assert result.root_blocker is None

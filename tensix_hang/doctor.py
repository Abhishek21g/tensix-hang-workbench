from __future__ import annotations

from tensix_hang.models import (
    CausalityEdge,
    CoreState,
    DoctorFinding,
    DoctorResult,
    HangGraph,
    RootBlocker,
    TriageEntry,
)
from tensix_hang.triage import top_triage_patterns


def diagnose_hang(
    cores: list[CoreState],
    triage_entries: list[TriageEntry],
    graph: HangGraph,
    active_ops: list[str],
) -> DoctorResult:
    findings: list[DoctorFinding] = []
    patterns = top_triage_patterns(triage_entries)

    reader_cb = next((entry for entry in patterns if entry.symbol == "cb_reserve_back"), None)
    writer_barrier = next((entry for entry in patterns if entry.symbol == "noc_semaphore_wait"), None)

    if reader_cb:
        findings.append(
            DoctorFinding(
                severity="critical",
                code="CB_RESERVE_BACKPRESSURE",
                message=(
                    f"{reader_cb.count} reader cores blocked at {reader_cb.file}:{reader_cb.line}"
                ),
                evidence="cb_in0.reserve_back cannot proceed — input circular buffer is full or undrained.",
            )
        )

    if writer_barrier:
        findings.append(
            DoctorFinding(
                severity="high",
                code="BARRIER_STALL",
                message=(
                    f"{writer_barrier.count} writer cores waiting on noc_semaphore_wait_min "
                    f"at {writer_barrier.file}:{writer_barrier.line}"
                ),
                evidence="Multicast / all-gather barrier cannot complete while receivers are stalled.",
            )
        )

    if active_ops:
        findings.append(
            DoctorFinding(
                severity="info",
                code="ACTIVE_OPS",
                message=f"Active host operations during hang: {', '.join(active_ops)}",
                evidence="Correlate device-side stall with in-flight TTNN device operations.",
            )
        )

    cycle = _detect_cycle(graph.edges)
    if cycle:
        findings.append(
            DoctorFinding(
                severity="high",
                code="DEPENDENCY_CYCLE",
                message="Potential circular wait detected in inferred causality graph.",
                evidence=" → ".join(cycle),
            )
        )

    root = _choose_root_blocker(reader_cb, writer_barrier, active_ops)
    recommendations = _recommendations(root, active_ops)

    status = "fail" if root else "pass"
    return DoctorResult(
        status=status,
        root_blocker=root,
        findings=findings,
        recommendations=recommendations,
    )


def _choose_root_blocker(
    reader_cb: TriageEntry | None,
    writer_barrier: TriageEntry | None,
    active_ops: list[str],
) -> RootBlocker | None:
    if reader_cb:
        op_hint = active_ops[0] if active_ops else "unknown op"
        return RootBlocker(
            kind="cb_reserve_back",
            location=f"{reader_cb.file}:{reader_cb.line}",
            affected_cores=reader_cb.count,
            confidence=0.86 if writer_barrier else 0.72,
            summary=(
                f"Receiver-side CB reserve stall during {op_hint}: readers cannot reserve cb_in0, "
                "preventing multicast delivery and leaving writers in barrier wait."
            ),
        )
    if writer_barrier:
        return RootBlocker(
            kind="noc_semaphore_wait",
            location=f"{writer_barrier.file}:{writer_barrier.line}",
            affected_cores=writer_barrier.count,
            confidence=0.65,
            summary="Writer-side barrier wait dominates; inspect multicast ack chain and semaphore updates.",
        )
    return None


def _recommendations(root: RootBlocker | None, active_ops: list[str]) -> list[str]:
    recs = [
        "Keep the hung process alive and capture watcher.log plus tt-triage in the same window.",
        "Compare receiver cb_in0 reserve counts against sender mcast completion on affected cores.",
    ]
    if root and root.kind == "cb_reserve_back":
        recs.extend(
            [
                "Inspect compute kernel pop/push on cb_in0 — undrained tiles block reserve_back.",
                "Verify mcast receiver count matches sender runtime args (expected receivers vs acks).",
            ]
        )
    if any("AllGather" in op or "Matmul" in op for op in active_ops):
        recs.append(
            "Bisect the active AllGather/Matmul op: rerun with watcher interval=1 on a single layer."
        )
    return recs


def _detect_cycle(edges: list[CausalityEdge]) -> list[str] | None:
    adjacency: dict[str, list[str]] = {}
    for edge in edges:
        if edge.relation in {"blocks", "depends_on"}:
            adjacency.setdefault(edge.source, []).append(edge.target)

    visited: set[str] = set()
    stack: set[str] = set()
    path: list[str] = []

    def dfs(node: str) -> list[str] | None:
        visited.add(node)
        stack.add(node)
        path.append(node)
        for neighbor in adjacency.get(node, []):
            if neighbor not in visited:
                found = dfs(neighbor)
                if found:
                    return found
            elif neighbor in stack:
                start = path.index(neighbor)
                return path[start:] + [neighbor]
        path.pop()
        stack.remove(node)
        return None

    for node in adjacency:
        if node not in visited:
            found = dfs(node)
            if found:
                return found
    return None

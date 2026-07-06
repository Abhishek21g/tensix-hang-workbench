from __future__ import annotations

from tensix_hang.models import CausalityEdge, CoreState, HangGraph, TriageEntry
from tensix_hang.watcher import summarize_watcher


def build_hang_graph(
    cores: list[CoreState],
    triage_entries: list[TriageEntry],
    active_ops: list[str],
) -> HangGraph:
    graph = HangGraph()
    watcher_summary = summarize_watcher(cores)

    for semantic, count in watcher_summary.items():
        graph.nodes.append(
            {
                "id": f"watcher:{semantic}",
                "kind": "watcher_state",
                "label": semantic,
                "count": count,
            }
        )

    for entry in triage_entries:
        node_id = f"triage:{entry.symbol}:{entry.file}:{entry.line}"
        graph.nodes.append(
            {
                "id": node_id,
                "kind": "triage_pattern",
                "label": f"{entry.symbol} @ {entry.file}:{entry.line}",
                "count": entry.count,
                "role": entry.role,
            }
        )

    for op in active_ops:
        graph.nodes.append({"id": f"op:{op}", "kind": "active_op", "label": op})

    reader_cb = _find_entry(triage_entries, "cb_reserve_back", role="reader")
    writer_barrier = _find_entry(triage_entries, "noc_semaphore_wait", role="writer")
    writer_noc = _find_entry(triage_entries, "noc_async_write_wait", role="writer")

    if reader_cb:
        graph.edges.append(
            CausalityEdge(
                source=f"triage:{reader_cb.symbol}:{reader_cb.file}:{reader_cb.line}",
                target="watcher:cb_reserve_back",
                relation="confirms",
                evidence=(
                    f"{reader_cb.count} reader cores blocked in cb_reserve_back; "
                    "receivers cannot accept multicast payload."
                ),
            )
        )

    if reader_cb and writer_barrier:
        graph.edges.append(
            CausalityEdge(
                source=f"triage:{reader_cb.symbol}:{reader_cb.file}:{reader_cb.line}",
                target=f"triage:{writer_barrier.symbol}:{writer_barrier.file}:{writer_barrier.line}",
                relation="blocks",
                evidence=(
                    "Readers cannot reserve cb_in0, so downstream writers remain in "
                    "noc_semaphore_wait_min waiting for ring/barrier completion."
                ),
            )
        )

    if writer_barrier and writer_noc:
        graph.edges.append(
            CausalityEdge(
                source=f"triage:{writer_barrier.symbol}:{writer_barrier.file}:{writer_barrier.line}",
                target=f"triage:{writer_noc.symbol}:{writer_noc.file}:{writer_noc.line}",
                relation="correlates",
                evidence="All-gather / matmul writer path stalled across multicast and barrier waits.",
            )
        )

    if active_ops:
        first_op = active_ops[0]
        if reader_cb:
            graph.edges.append(
                CausalityEdge(
                    source=f"op:{first_op}",
                    target=f"triage:{reader_cb.symbol}:{reader_cb.file}:{reader_cb.line}",
                    relation="context",
                    evidence=f"Hang observed while {', '.join(active_ops)} were active.",
                )
            )

    return graph


def _find_entry(
    entries: list[TriageEntry],
    symbol: str,
    role: str | None = None,
) -> TriageEntry | None:
    matches = [
        entry
        for entry in entries
        if entry.symbol == symbol and (role is None or entry.role == role)
    ]
    if not matches:
        return None
    return max(matches, key=lambda entry: entry.count)

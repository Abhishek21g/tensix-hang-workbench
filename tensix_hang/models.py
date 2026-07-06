from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RiscState:
    risc: str
    waypoints: list[str]
    semantic: str | None = None


@dataclass
class CoreState:
    x: int
    y: int
    riscs: list[RiscState] = field(default_factory=list)
    kernel_ids: list[int] = field(default_factory=list)

    @property
    def coord(self) -> tuple[int, int]:
        return (self.x, self.y)


@dataclass
class TriageEntry:
    role: str
    count: int
    file: str
    line: int
    symbol: str
    cores: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class CausalityEdge:
    source: str
    target: str
    relation: str
    evidence: str


@dataclass
class HangGraph:
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[CausalityEdge] = field(default_factory=list)


@dataclass
class RootBlocker:
    kind: str
    location: str
    affected_cores: int
    confidence: float
    summary: str


@dataclass
class DoctorFinding:
    severity: str
    code: str
    message: str
    evidence: str


@dataclass
class DoctorResult:
    status: str
    root_blocker: RootBlocker | None
    findings: list[DoctorFinding] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class PlanManifest:
    run_id: str
    demo: str | None
    scenario: str
    watcher_path: str
    triage_path: str
    reference_issue: str | None = None
    active_ops: list[str] = field(default_factory=list)


@dataclass
class RunManifest:
    run_id: str
    demo: str | None
    scenario: str
    status: str
    core_count: int
    triage_patterns: int
    graph_nodes: int
    graph_edges: int


def to_json(obj: Any) -> dict[str, Any]:
    if hasattr(obj, "__dataclass_fields__"):
        return asdict(obj)
    raise TypeError(f"Unsupported type: {type(obj)!r}")

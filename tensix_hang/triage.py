from __future__ import annotations

import re

from tensix_hang.errors import ArtifactError
from tensix_hang.models import TriageEntry
from tensix_hang.waypoints import TRIAGE_SYMBOLS

AGGREGATE_LINE = re.compile(
    r"(?P<count>\d+)\s+(?P<role>\w+)\s+cores\s+at\s+"
    r"(?P<file>[\w./_-]+):(?P<line>\d+)\s*(?:\((?P<symbol>[^)]+)\))?",
    re.IGNORECASE,
)
DETAIL_LINE = re.compile(
    r"core\s+\((?P<x>\d+),\s*(?P<y>\d+)\)\s+(?P<role>\w+):\s+"
    r"(?P<file>[\w./_-]+):(?P<line>\d+)\s+(?P<symbol>\w+)",
    re.IGNORECASE,
)
ACTIVE_OP = re.compile(r"active\s+ops?:\s*(?P<ops>.+)$", re.IGNORECASE | re.MULTILINE)


def _normalize_symbol(symbol: str | None, file: str, line: int) -> str:
    if symbol:
        cleaned = symbol.strip().lower()
        return TRIAGE_SYMBOLS.get(cleaned, cleaned)
    lowered = file.lower()
    if "reader" in lowered and line == 119:
        return "cb_reserve_back"
    if "writer" in lowered and line == 271:
        return "noc_semaphore_wait"
    if "writer" in lowered and line == 217:
        return "noc_async_write_wait"
    return f"{file}:{line}"


def parse_triage_dump(text: str) -> tuple[list[TriageEntry], list[str]]:
    entries: list[TriageEntry] = []
    cores_by_key: dict[tuple[str, int, str], list[tuple[int, int]]] = {}

    for match in DETAIL_LINE.finditer(text):
        file = match.group("file")
        line = int(match.group("line"))
        symbol = _normalize_symbol(match.group("symbol"), file, line)
        key = (file, line, symbol)
        cores_by_key.setdefault(key, []).append((int(match.group("x")), int(match.group("y"))))

    for match in AGGREGATE_LINE.finditer(text):
        file = match.group("file")
        line = int(match.group("line"))
        role = match.group("role").lower()
        symbol = _normalize_symbol(match.group("symbol"), file, line)
        key = (file, line, symbol)
        entries.append(
            TriageEntry(
                role=role,
                count=int(match.group("count")),
                file=file,
                line=line,
                symbol=symbol,
                cores=cores_by_key.get(key, []),
            )
        )

    if not entries:
        raise ArtifactError("No triage callstack patterns found")

    active_ops: list[str] = []
    for match in ACTIVE_OP.finditer(text):
        active_ops.extend(part.strip() for part in match.group("ops").split(",") if part.strip())

    return entries, active_ops


def top_triage_patterns(entries: list[TriageEntry], limit: int = 5) -> list[TriageEntry]:
    return sorted(entries, key=lambda entry: (-entry.count, entry.symbol))[:limit]

from __future__ import annotations

import re

from tensix_hang.errors import ArtifactError
from tensix_hang.models import CoreState, RiscState
from tensix_hang.waypoints import decode_waypoint, dominant_waypoint

CORE_LINE = re.compile(
    r"Core\s+\(x=(?P<x>\d+),y=(?P<y>\d+)\):\s+"
    r"(?P<riscs>[^\n]+?)(?:\s+rmsg:|$)",
    re.IGNORECASE,
)
KERNEL_IDS = re.compile(r"k_ids:(?P<ids>[\d|]+)")
RISC_NAMES = ("BRISC", "NCRISC", "TRISC0", "TRISC1", "TRISC2")


def parse_watcher_log(text: str) -> list[CoreState]:
    cores: list[CoreState] = []
    for match in CORE_LINE.finditer(text):
        x = int(match.group("x"))
        y = int(match.group("y"))
        segment = match.group("riscs").strip()
        waypoints = [part.strip() for part in segment.split(",") if part.strip()]
        riscs: list[RiscState] = []
        for index, code in enumerate(waypoints[: len(RISC_NAMES)]):
            semantic = decode_waypoint(code)
            riscs.append(RiscState(risc=RISC_NAMES[index], waypoints=[code], semantic=semantic))
        tail = text[match.end() : match.end() + 120]
        kernel_match = KERNEL_IDS.search(tail)
        kernel_ids = []
        if kernel_match:
            kernel_ids = [int(part) for part in kernel_match.group("ids").split("|") if part]
        cores.append(CoreState(x=x, y=y, riscs=riscs, kernel_ids=kernel_ids))
    if not cores:
        raise ArtifactError("No core entries found in watcher.log")
    return cores


def summarize_watcher(cores: list[CoreState]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for core in cores:
        for risc in core.riscs:
            label = risc.semantic or dominant_waypoint(risc.waypoints)
            counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

from __future__ import annotations

# Waypoint mnemonics documented in tt-metal dataflow/compute APIs and matmul lab 3.
WAYPOINT_SEMANTICS: dict[str, str] = {
    "CWFW": "cb_wait_front",
    "CWFD": "cb_wait_front_done",
    "CRBW": "cb_reserve_back",
    "CRBD": "cb_reserve_back_done",
    "CPW": "cb_push_back",
    "CPD": "cb_push_back_done",
    "CPFW": "cb_pop_front",
    "CPFD": "cb_pop_front_done",
    "NSW": "noc_semaphore_wait",
    "NSD": "noc_semaphore_done",
    "NSS": "noc_semaphore_set",
    "NAW": "noc_async_write_wait",
    "NAD": "noc_async_write_done",
    "NARW": "noc_async_read_wait",
    "NARD": "noc_async_read_done",
    "R": "running",
    "W": "waiting",
}

BLOCKING_WAYPOINTS = {
    "cb_wait_front",
    "cb_reserve_back",
    "noc_semaphore_wait",
    "noc_async_write_wait",
    "noc_async_read_wait",
}

TRIAGE_SYMBOLS: dict[str, str] = {
    "cb_reserve_back": "cb_reserve_back",
    "noc_semaphore_wait_min": "noc_semaphore_wait",
    "noc_semaphore_wait": "noc_semaphore_wait",
    "noc_async_write_barrier": "noc_async_write_wait",
}


def decode_waypoint(code: str) -> str:
    cleaned = code.strip().upper()
    if not cleaned or cleaned == "R":
        return "running"
    return WAYPOINT_SEMANTICS.get(cleaned, f"unknown:{cleaned}")


def dominant_waypoint(waypoints: list[str]) -> str:
    semantics = [decode_waypoint(code) for code in waypoints if code.strip()]
    for semantic in semantics:
        if semantic in BLOCKING_WAYPOINTS:
            return semantic
    return semantics[0] if semantics else "unknown"

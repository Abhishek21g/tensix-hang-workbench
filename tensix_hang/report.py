from __future__ import annotations

from pathlib import Path

from tensix_hang.store import RunStore


def write_report(run_dir: Path, store: RunStore | None = None) -> Path:
    run_store = store or RunStore()
    manifest = run_store.read_json(run_dir, "manifest.json")
    doctor = run_store.read_json(run_dir, "doctor.json")
    triage = run_store.read_json(run_dir, "triage.json")
    graph = run_store.read_json(run_dir, "graph.json")
    watcher_summary = run_store.read_json(run_dir, "watcher_summary.json")

    root = doctor.get("root_blocker")
    lines = [
        f"# Tensix Hang Workbench Report — {manifest['scenario']}",
        "",
        f"- **Run ID:** `{manifest['run_id']}`",
        f"- **Status:** `{manifest['status']}`",
        f"- **Demo:** `{manifest.get('demo') or 'live'}`",
        f"- **Cores parsed:** {manifest['core_count']}",
        f"- **Triage patterns:** {manifest['triage_patterns']}",
        "",
        "## Root blocker",
        "",
    ]

    if root:
        lines.extend(
            [
                f"**{root['kind']}** at `{root['location']}` "
                f"({root['affected_cores']} cores, confidence {root['confidence']:.0%})",
                "",
                root["summary"],
                "",
            ]
        )
    else:
        lines.append("_No dominant root blocker identified._")
        lines.append("")

    lines.extend(["## Active operations", ""])
    if triage.get("active_ops"):
        for op in triage["active_ops"]:
            lines.append(f"- {op}")
    else:
        lines.append("- (none recorded)")
    lines.extend(["", "## Watcher state summary", ""])
    for state, count in watcher_summary["states"].items():
        lines.append(f"- `{state}`: {count}")

    lines.extend(["", "## Doctor findings", ""])
    for finding in doctor.get("findings", []):
        lines.append(
            f"- **[{finding['severity']}] {finding['code']}** — {finding['message']}"
        )

    lines.extend(["", "## Recommendations", ""])
    for rec in doctor.get("recommendations", []):
        lines.append(f"- {rec}")

    lines.extend(["", "## Causality edges", ""])
    for edge in graph.get("edges", []):
        lines.append(
            f"- `{edge['source']}` —({edge['relation']})→ `{edge['target']}`: {edge['evidence']}"
        )

    report_path = run_dir / "report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from tensix_hang.demos import plan_to_dict
from tensix_hang.errors import HangWorkbenchError
from tensix_hang.planner import build_plan, plan_summary
from tensix_hang.report import write_report
from tensix_hang.runner import execute_run
from tensix_hang.store import RunStore


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except HangWorkbenchError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tensix-hang",
        description=(
            "Plan, run, doctor, and report on Tenstorrent hang artifacts "
            "(watcher.log + tt-triage dumps)."
        ),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("out/receipts"),
        help="Receipt output directory (default: out/receipts).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser(
        "plan",
        help="Validate inputs and emit a pre-run plan manifest.",
    )
    _add_input_args(plan_parser)
    plan_parser.add_argument("--json", action="store_true", dest="as_json")
    plan_parser.set_defaults(handler=_cmd_plan)

    run_parser = subparsers.add_parser(
        "run",
        help="Parse hang artifacts, build causality graph, and write receipts.",
    )
    _add_input_args(run_parser)
    run_parser.add_argument("--json", action="store_true", dest="as_json")
    run_parser.set_defaults(handler=_cmd_run)

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Show doctor findings for a completed run.",
    )
    doctor_parser.add_argument(
        "run",
        nargs="?",
        default="latest",
        help="Run id, run directory, or 'latest'.",
    )
    doctor_parser.add_argument("--json", action="store_true", dest="as_json")
    doctor_parser.set_defaults(handler=_cmd_doctor)

    report_parser = subparsers.add_parser(
        "report",
        help="Generate markdown report for a completed run.",
    )
    report_parser.add_argument(
        "run",
        nargs="?",
        default="latest",
        help="Run id, run directory, or 'latest'.",
    )
    report_parser.add_argument(
        "--open",
        action="store_true",
        help="Print report path after generation.",
    )
    report_parser.set_defaults(handler=_cmd_report)

    return parser


def _add_input_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--demo",
        help="Bundled demo fixture name (e.g. deepseek-quad-mcast).",
    )
    parser.add_argument("--watcher", type=Path, help="Path to watcher.log")
    parser.add_argument("--triage", type=Path, help="Path to tt-triage dump")
    parser.add_argument("--scenario", help="Scenario label for live artifacts")


def _store(args: argparse.Namespace) -> RunStore:
    return RunStore(root=args.out)


def _cmd_plan(args: argparse.Namespace) -> int:
    store = _store(args)
    plan = build_plan(
        demo=args.demo,
        watcher=args.watcher,
        triage=args.triage,
        scenario=args.scenario,
        store=store,
    )
    payload = plan_summary(plan)
    if args.as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"run_id: {plan.run_id}")
        print(f"scenario: {plan.scenario}")
        print(f"demo: {plan.demo or '-'}")
        print(f"watcher: {plan.watcher_path}")
        print(f"triage: {plan.triage_path}")
        if plan.reference_issue:
            print(f"reference_issue: {plan.reference_issue}")
    store.write_json(plan.run_id, "plan.json", plan_to_dict(plan))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    store = _store(args)
    if args.demo or (args.watcher and args.triage):
        plan_obj = build_plan(
            demo=args.demo,
            watcher=args.watcher,
            triage=args.triage,
            scenario=args.scenario,
            store=store,
        )
    else:
        from tensix_hang.models import PlanManifest

        latest = store.latest_run()
        plan_data = json.loads((latest / "plan.json").read_text(encoding="utf-8"))
        plan_obj = PlanManifest(**plan_data)
    run_dir = execute_run(plan_obj, store=store)
    report_path = write_report(run_dir, store=store)
    payload = store.read_json(run_dir, "manifest.json")
    if args.as_json:
        print(
            json.dumps(
                {
                    "run_dir": str(run_dir),
                    "report": str(report_path),
                    "manifest": payload,
                },
                indent=2,
            )
        )
    else:
        print(f"run_dir: {run_dir}")
        print(f"report: {report_path}")
        print(f"status: {payload['status']}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    store = _store(args)
    run_dir = store.resolve_run(args.run)
    doctor = store.read_json(run_dir, "doctor.json")
    if args.as_json:
        print(json.dumps(doctor, indent=2))
        return 0

    root = doctor.get("root_blocker")
    print(f"status: {doctor['status']}")
    if root:
        print(f"root_blocker: {root['kind']} @ {root['location']}")
        print(f"confidence: {root['confidence']:.0%}")
        print(f"summary: {root['summary']}")
    print("findings:")
    for finding in doctor.get("findings", []):
        print(f"  [{finding['severity']}] {finding['code']}: {finding['message']}")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    store = _store(args)
    run_dir = store.resolve_run(args.run)
    report_path = write_report(run_dir, store=store)
    if args.open or not sys.stdout.isatty():
        print(report_path)
    else:
        print(f"report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Tensix Hang Workbench

**Plan → run → doctor → report** for Tenstorrent device hang artifacts.

When a TT-Metalium model hangs, engineers manually cross-reference `watcher.log`, `tt-triage` callstacks, and kernel source across dozens of cores. This workbench connects those artifacts into a **causality receipt** with a named root blocker.

> Product thesis: We built Tensix Hang Workbench so TT kernel and model engineers can identify hang root cause without manual multi-tool forensics.

**This is not a Compiler Explorer / Godbolt tool.** See `agent/COMPANY_PROBLEM_CANVAS.md` in the parent workspace for PR vs product separation.

## Quick start (mock demo, no hardware)

```bash
pip install -e ".[dev]"
pytest -q
tensix-hang plan --demo deepseek-quad-mcast
tensix-hang run --demo deepseek-quad-mcast
tensix-hang doctor latest
tensix-hang report latest
```

Receipts land in `out/receipts/<run-id>/`:
- `manifest.json` — run summary
- `graph.json` — inferred causality edges
- `doctor.json` — root blocker + findings
- `report.md` — human-readable report

## Live artifacts

```bash
export TT_METAL_WATCHER=10
# ... reproduce hang, keep process alive ...
./tools/tt-triage.py --verbosity=4 --dev=0 > triage.txt

tensix-hang run --watcher generated/watcher/watcher.log --triage triage.txt --scenario my-hang
```

## Bundled demo

`fixtures/deepseek-quad-mcast/` models the public [tt-metal#44280](https://github.com/tenstorrent/tt-metal/issues/44280) pattern:
- 768 reader cores at `cb_reserve_back`
- 768 writer cores at `noc_semaphore_wait_min`
- Active AllGather / Matmul ops during warmup stall

## CLI

| Command | Purpose |
|---------|---------|
| `plan` | Validate inputs, assign run id |
| `run` | Parse artifacts, build graph, write receipts |
| `doctor` | Show root blocker and findings |
| `report` | Generate markdown report |

All commands support `--json` where applicable.

## References

- [tt-metal matmul lab — Debugging Hangs with Watcher](https://github.com/tenstorrent/tt-metal/blob/main/docs/source/tt-metalium/tt_metal/labs/matmul/lab3/lab3.rst)
- [tt-metal#44280](https://github.com/tenstorrent/tt-metal/issues/44280) — DeepSeek QUAD prefill hang
- [tt-metal#6098](https://github.com/tenstorrent/tt-metal/issues/6098) — watcher assert filenames

## License

MIT

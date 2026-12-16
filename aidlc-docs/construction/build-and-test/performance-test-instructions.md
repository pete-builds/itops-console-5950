# Performance Test Instructions: itops-console

**Stage**: CONSTRUCTION: Build and Test

Performance targets were set per unit and are measured once on the demo
laptop, not timed in CI (U1 NFR Q2, U2 NFR Q3, U3 NFR Q5). Load and stress
testing do not apply: one technician uses one local console.

| Target | Source | How to measure |
|---|---|---|
| `score_device` under 5 ms per device | U1-NFR-5 | Score all 22 fixture devices in a loop and divide (pure function) |
| Startup under 3 s (settings, policy, engine, first device list) | U2-NFR-7 | Time `load_configuration` + `build` + `start` |
| One device scored through the in-memory engine under 200 ms | U2-NFR-7 | Time `ScoringService.score_device` per fixture device |
| Console overhead per tool call under 50 ms | U3-NFR-9 | Time `ToolRegistry.call` for each investigation tool |
| A typical live question answered within 60 s | U3-NFR-9 | `scripts/smoke_live.py` prints the elapsed session time |

## Run

```bash
uv run python - <<'EOF'
import asyncio, time
from datetime import UTC, datetime
from demo_engine.fleet import DEVICES
from itops_console.main import build, load_configuration, start, stop
from itops_console.agent.tools import ToolRegistry
from itops_console.baseline.certification import score_device
from itops_console.mcp.evidence import to_device_evidence

async def main():
    t0 = time.perf_counter()
    settings, policy = load_configuration({"TRANSCRIPT_DIR": "/tmp/itops-perf/t", "LOG_DIR": "/tmp/itops-perf/l"}, None)
    c = build(settings, policy, clock=lambda: datetime.now(UTC))
    await start(c)
    print(f"startup {time.perf_counter() - t0:.3f} s")
    t1 = time.perf_counter()
    for d in DEVICES:
        await c.scoring.score_device(d.device_id, "0123456789abcdef")
    print(f"scoring via engine {(time.perf_counter() - t1) / len(DEVICES) * 1000:.2f} ms per device")
    reg = ToolRegistry(c.read)
    t2 = time.perf_counter()
    for name in sorted(reg.names() - {"list_remediation_catalog"}):
        await reg.call("c", name, '{"device_id": "DEMO-W-003"}', "DEMO-W-003")
    print(f"tool call overhead {(time.perf_counter() - t2) / 7 * 1000:.2f} ms per call")
    evidence = [to_device_evidence(await c.read.get_evidence(d.device_id)) for d in DEVICES]
    await stop(c)
    now, rounds = datetime.now(UTC), 200
    t3 = time.perf_counter()
    for _ in range(rounds):
        for e in evidence:
            score_device(e, policy, now)
    print(f"pure score_device {(time.perf_counter() - t3) / (rounds * len(evidence)) * 1000:.3f} ms per device")

asyncio.run(main())
EOF
```

Record the printed numbers in `build-and-test-summary.md`.

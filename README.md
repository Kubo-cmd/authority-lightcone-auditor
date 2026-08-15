# authority-lightcone-auditor

Causal-past authority checks for one agent decision.

An adapter, never an authority. Reconstructs the decision's causal past from vector clocks. Accepts only support that happened-before the decision. Rejects late evidence even when its wall-clock stamp sorts earlier. Rejects heartbeat freshness as execution evidence. Emits a minimal missing-authority-edge witness with stable bytes.

Local library. Not a fork. Not on PyPI. No GitHub remote.

## Why this exists

Most provenance systems prove that evidence exists in a log. This checks whether the deciding actor could have depended on that evidence at decision time.

Vector clocks, DAGs, and event logs are prior art. No novelty is claimed for those ingredients. The contract is the join: causal visibility × cited authority × counterexample witness.

Adjacent crowded lanes not extracted this tick: generic decision-provenance (rootsign, APS, agentweave), interpolated sphere-packing placeholders.

## Install

```bash
cd authority-lightcone-auditor
python3 -m pip install -e ".[dev]"
```

## API

```python
from authority_lightcone import Trace, audit_decision, validate_witness

trace = Trace()
trace.add(
    event_id="obs-a",
    actor="agent-a",
    kind="observation",
    wall_clock="2026-08-15T10:00:00+00:00",
    vector_clock={"agent-a": 1},
)
trace.add(
    event_id="dec-1",
    actor="council",
    kind="decision",
    wall_clock="2026-08-15T10:01:00+00:00",
    vector_clock={"agent-a": 1, "council": 1},
    cites=("obs-a",),
)
print(validate_witness(audit_decision(trace, "dec-1"))["healthy"])
```

## CLI

```bash
python3 -m authority_lightcone audit trace.json dec-1
```

## Tests

```bash
python3 -m pytest tests/ -q
```

The fixture covers two async agents, one Council decision, one late test result, and one synthetic heartbeat.

## License

MIT

# Changelog

## 0.1.1

- `validate_witness` fail-closed on extra keys, digest mismatch, and grant claims.
- CLI: `audit TRACE.json DECISION_ID`. Unknown command exits 2.
- Fail-closed tests for tokens, kinds, clocks, concurrent past, heartbeat-in-past.
- CONTRIBUTING.md. `py.typed`.

## 0.1.0

- Causal-past audit for cited decision support.
- Reject late evidence and heartbeat-as-execution.
- Deterministic witness bytes.

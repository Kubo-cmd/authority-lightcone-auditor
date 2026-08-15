from __future__ import annotations

import json
from pathlib import Path

import pytest

from authority_lightcone import (
    LightconeError,
    Trace,
    __version__,
    audit_decision,
    load_trace,
    validate_witness,
)
from authority_lightcone.__main__ import main


def _obs(trace: Trace, event_id: str = "obs-a", clock: dict | None = None) -> None:
    trace.add(
        event_id=event_id,
        actor="agent-a",
        kind="observation",
        wall_clock="2026-08-15T10:00:00+00:00",
        vector_clock=clock or {"agent-a": 1},
    )


def test_invalid_event_token() -> None:
    trace = Trace()
    with pytest.raises(LightconeError, match="invalid event_id"):
        _obs(trace, event_id="Bad ID")


def test_invalid_kind() -> None:
    trace = Trace()
    with pytest.raises(LightconeError, match="invalid kind"):
        trace.add(
            event_id="e1",
            actor="agent-a",
            kind="approval",
            wall_clock="2026-08-15T10:00:00+00:00",
            vector_clock={"agent-a": 1},
        )


def test_negative_clock() -> None:
    trace = Trace()
    with pytest.raises(LightconeError, match="non-negative"):
        trace.add(
            event_id="e1",
            actor="agent-a",
            kind="observation",
            wall_clock="2026-08-15T10:00:00+00:00",
            vector_clock={"agent-a": -1},
        )


def test_duplicate_cites() -> None:
    trace = Trace()
    _obs(trace)
    with pytest.raises(LightconeError, match="duplicate cite"):
        trace.add(
            event_id="dec-dup",
            actor="council",
            kind="decision",
            wall_clock="2026-08-15T10:01:00+00:00",
            vector_clock={"agent-a": 1, "council": 1},
            cites=("obs-a", "obs-a"),
        )


def test_non_decision_target() -> None:
    trace = Trace()
    _obs(trace)
    with pytest.raises(LightconeError, match="not a decision"):
        audit_decision(trace, "obs-a")


def test_concurrent_clocks_are_outside_causal_past() -> None:
    trace = Trace()
    trace.add(
        event_id="obs-b",
        actor="agent-b",
        kind="observation",
        wall_clock="2026-08-15T09:00:00+00:00",
        vector_clock={"agent-b": 1},
    )
    trace.add(
        event_id="dec-conc",
        actor="council",
        kind="decision",
        wall_clock="2026-08-15T10:01:00+00:00",
        vector_clock={"agent-a": 1, "council": 1},
        cites=("obs-b",),
    )
    witness = audit_decision(trace, "dec-conc")
    assert witness["rejected_support"][0]["reason"] == "outside_causal_past"
    assert witness["healthy"] is False


def test_heartbeat_in_causal_past_still_rejected() -> None:
    trace = Trace()
    trace.add(
        event_id="hb-ok",
        actor="agent-a",
        kind="heartbeat",
        wall_clock="2026-08-15T10:00:00+00:00",
        vector_clock={"agent-a": 1},
    )
    trace.add(
        event_id="dec-hb",
        actor="council",
        kind="decision",
        wall_clock="2026-08-15T10:01:00+00:00",
        vector_clock={"agent-a": 1, "council": 1},
        cites=("hb-ok",),
    )
    witness = audit_decision(trace, "dec-hb")
    assert witness["rejected_support"][0]["reason"] == "heartbeat_not_execution_evidence"


def test_validate_witness_rejects_grant_and_extra_and_tamper() -> None:
    trace = Trace()
    _obs(trace)
    trace.add(
        event_id="dec-ok",
        actor="council",
        kind="decision",
        wall_clock="2026-08-15T10:01:00+00:00",
        vector_clock={"agent-a": 1, "council": 1},
        cites=("obs-a",),
    )
    witness = audit_decision(trace, "dec-ok")
    assert validate_witness(witness) == witness

    granted = dict(witness)
    granted["authorization_granted"] = True
    with pytest.raises(LightconeError, match="cannot grant"):
        validate_witness(granted)

    extra = dict(witness)
    extra["note"] = "side channel"
    with pytest.raises(LightconeError, match="extra witness"):
        validate_witness(extra)

    tampered = dict(witness)
    tampered["accepted_support"] = ["obs-a", "ghost"]
    with pytest.raises(LightconeError, match="digest mismatch"):
        validate_witness(tampered)


def test_load_trace_rejects_extra_event_field() -> None:
    with pytest.raises(LightconeError, match="extra event"):
        load_trace([{
            "event_id": "obs-a",
            "actor": "agent-a",
            "kind": "observation",
            "wall_clock": "2026-08-15T10:00:00+00:00",
            "vector_clock": {"agent-a": 1},
            "secret": True,
        }])


def test_cli_audit_and_unknown(tmp_path: Path) -> None:
    events = [
        {
            "event_id": "obs-a",
            "actor": "agent-a",
            "kind": "observation",
            "wall_clock": "2026-08-15T10:00:00+00:00",
            "vector_clock": {"agent-a": 1},
        },
        {
            "event_id": "dec-1",
            "actor": "council",
            "kind": "decision",
            "wall_clock": "2026-08-15T10:01:00+00:00",
            "vector_clock": {"agent-a": 1, "council": 1},
            "cites": ["obs-a"],
        },
    ]
    path = tmp_path / "trace.json"
    path.write_text(json.dumps(events), encoding="utf-8")
    assert main(["audit", str(path), "dec-1"]) == 0
    assert main(["wat"]) == 2
    assert main(["--version"]) == 0
    assert __version__ == "0.1.1"

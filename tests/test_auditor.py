from __future__ import annotations

from authority_lightcone import (
    HEARTBEAT,
    LightconeError,
    Trace,
    audit_decision,
    happens_before,
    witness_bytes,
    witness_digest,
)


def _fixture() -> Trace:
    """Two agents, one decision, one late test, one heartbeat."""
    trace = Trace()
    # agent-a observes locally
    trace.add(
        event_id="obs-a",
        actor="agent-a",
        kind="observation",
        wall_clock="2026-08-15T10:00:00+00:00",
        vector_clock={"agent-a": 1},
        payload={"seen": "local metric"},
    )
    # agent-b records a test later in its own clock, but stamps an earlier wall time
    trace.add(
        event_id="test-late",
        actor="agent-b",
        kind="test_result",
        wall_clock="2026-08-15T09:59:00+00:00",
        vector_clock={"agent-b": 1},
        payload={"passed": True},
    )
    # synthetic liveness
    trace.add(
        event_id="hb-1",
        actor="agent-a",
        kind=HEARTBEAT,
        wall_clock="2026-08-15T10:00:30+00:00",
        vector_clock={"agent-a": 2},
    )
    # council decides after obs-a only
    trace.add(
        event_id="dec-1",
        actor="council",
        kind="decision",
        wall_clock="2026-08-15T10:01:00+00:00",
        vector_clock={"agent-a": 1, "council": 1},
        cites=("obs-a", "test-late", "hb-1"),
        payload={"action": "ship"},
    )
    return trace


def test_happens_before() -> None:
    assert happens_before({"a": 1}, {"a": 2, "b": 0}) is True
    assert happens_before({"a": 1}, {"a": 1}) is False
    assert happens_before({"a": 1, "b": 1}, {"a": 2}) is False


def test_visible_observation_is_accepted() -> None:
    witness = audit_decision(_fixture(), "dec-1")
    assert "obs-a" in witness["accepted_support"]


def test_late_test_rejected_even_if_wall_clock_earlier() -> None:
    witness = audit_decision(_fixture(), "dec-1")
    reasons = {item["event_id"]: item["reason"] for item in witness["rejected_support"]}
    assert reasons["test-late"] == "outside_causal_past"
    # wall clock of the test is earlier than the decision
    assert "2026-08-15T09:59:00+00:00" < "2026-08-15T10:01:00+00:00"


def test_heartbeat_is_not_execution_evidence() -> None:
    witness = audit_decision(_fixture(), "dec-1")
    reasons = {item["event_id"]: item["reason"] for item in witness["rejected_support"]}
    assert reasons["hb-1"] == "heartbeat_not_execution_evidence"


def test_minimal_missing_edges() -> None:
    witness = audit_decision(_fixture(), "dec-1")
    edges = {(item["to"], item["reason"]) for item in witness["minimal_missing_edges"]}
    assert ("test-late", "outside_causal_past") in edges
    assert ("hb-1", "heartbeat_not_execution_evidence") in edges
    assert witness["healthy"] is False
    assert witness["authorization_granted"] is False


def test_witness_bytes_are_stable() -> None:
    first = audit_decision(_fixture(), "dec-1")
    second = audit_decision(_fixture(), "dec-1")
    assert witness_bytes(first) == witness_bytes(second)
    assert witness_digest(first) == first["witness_sha256"]


def test_visible_test_is_accepted() -> None:
    trace = Trace()
    trace.add(
        event_id="test-ok",
        actor="agent-b",
        kind="test_result",
        wall_clock="2026-08-15T10:00:00+00:00",
        vector_clock={"agent-b": 1},
    )
    trace.add(
        event_id="dec-ok",
        actor="council",
        kind="decision",
        wall_clock="2026-08-15T10:02:00+00:00",
        vector_clock={"agent-b": 1, "council": 1},
        cites=("test-ok",),
    )
    witness = audit_decision(trace, "dec-ok")
    assert witness["healthy"] is True
    assert witness["accepted_support"] == ["test-ok"]


def test_missing_cite_is_an_edge() -> None:
    trace = Trace()
    trace.add(
        event_id="dec-miss",
        actor="council",
        kind="decision",
        wall_clock="2026-08-15T10:00:00+00:00",
        vector_clock={"council": 1},
        cites=("never-logged",),
    )
    witness = audit_decision(trace, "dec-miss")
    assert witness["minimal_missing_edges"][0]["reason"] == "missing_event"


def test_duplicate_event_rejected() -> None:
    trace = Trace()
    trace.add(
        event_id="e1",
        actor="agent-a",
        kind="observation",
        wall_clock="2026-08-15T10:00:00+00:00",
        vector_clock={"agent-a": 1},
    )
    try:
        trace.add(
            event_id="e1",
            actor="agent-a",
            kind="observation",
            wall_clock="2026-08-15T10:00:01+00:00",
            vector_clock={"agent-a": 2},
        )
    except LightconeError as exc:
        assert "duplicate" in str(exc)
    else:
        raise AssertionError("expected duplicate rejection")

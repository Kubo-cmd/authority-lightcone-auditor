"""Causal-past authority auditor.

Adapter only. Verifies that cited support for a decision was causally
visible to the deciding actor. Does not vote, dispatch, or grant authority.

Vector clocks, DAGs, and event logs are prior art. The contract here is:
cited support must lie in the decision's causal past; wall-clock order
is not authority; heartbeat freshness is not execution evidence.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

SCHEMA = "authority_lightcone/v1"
DECISION = "decision"
TEST_RESULT = "test_result"
HEARTBEAT = "heartbeat"
OBSERVATION = "observation"
KINDS = frozenset({DECISION, TEST_RESULT, HEARTBEAT, OBSERVATION})
WITNESS_FIELDS = (
    "schema_version",
    "decision_id",
    "actor",
    "accepted_support",
    "rejected_support",
    "minimal_missing_edges",
    "healthy",
    "advisory_only",
    "authorization_granted",
    "witness_sha256",
)
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,127}$")


class LightconeError(ValueError):
    """Raised when a trace or event violates the contract."""


def _token(value: object, field: str) -> str:
    text = str(value or "").strip().lower()
    if not _ID_RE.fullmatch(text):
        raise LightconeError(f"invalid {field}")
    return text


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def witness_bytes(payload: Mapping[str, Any]) -> bytes:
    """Deterministic witness encoding. Same dict always yields same bytes."""
    return _canonical(payload).encode("utf-8")


def witness_digest(payload: Mapping[str, Any]) -> str:
    body = {key: value for key, value in payload.items() if key != "witness_sha256"}
    return hashlib.sha256(witness_bytes(body)).hexdigest()


def happens_before(left: Mapping[str, int], right: Mapping[str, int]) -> bool:
    """True if left happened-before right (componentwise <= and not equal)."""
    keys = set(left) | set(right)
    le = True
    lt = False
    for key in keys:
        a = int(left.get(key, 0))
        b = int(right.get(key, 0))
        if a > b:
            le = False
            break
        if a < b:
            lt = True
    return le and lt


@dataclass(frozen=True)
class Event:
    event_id: str
    actor: str
    kind: str
    wall_clock: str
    vector_clock: dict[str, int]
    cites: tuple[str, ...]
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "actor": self.actor,
            "kind": self.kind,
            "wall_clock": self.wall_clock,
            "vector_clock": dict(sorted(self.vector_clock.items())),
            "cites": list(self.cites),
            "payload": self.payload,
        }


class Trace:
    """In-memory event log. No files, no network."""

    def __init__(self) -> None:
        self._events: dict[str, Event] = {}
        self._order: list[str] = []

    def add(
        self,
        *,
        event_id: str,
        actor: str,
        kind: str,
        wall_clock: str,
        vector_clock: Mapping[str, int],
        cites: Sequence[str] = (),
        payload: Mapping[str, Any] | None = None,
    ) -> Event:
        eid = _token(event_id, "event_id")
        if eid in self._events:
            raise LightconeError("duplicate event_id")
        actor_id = _token(actor, "actor")
        kind_n = str(kind or "").strip().lower()
        if kind_n not in KINDS:
            raise LightconeError("invalid kind")
        clock = {_token(k, "clock actor"): int(v) for k, v in dict(vector_clock).items()}
        if any(v < 0 for v in clock.values()):
            raise LightconeError("vector clock must be non-negative")
        cited = tuple(_token(item, "cite") for item in cites)
        if len(set(cited)) != len(cited):
            raise LightconeError("duplicate cite")
        stamp = str(wall_clock or "").strip()
        if not stamp or "T" not in stamp:
            raise LightconeError("wall_clock must be an explicit timestamp")
        event = Event(
            event_id=eid,
            actor=actor_id,
            kind=kind_n,
            wall_clock=stamp,
            vector_clock=clock,
            cites=cited,
            payload=dict(payload or {}),
        )
        self._events[eid] = event
        self._order.append(eid)
        return event

    def get(self, event_id: str) -> Event:
        try:
            return self._events[event_id]
        except KeyError as exc:
            raise LightconeError(f"unknown event {event_id}") from exc

    def events(self) -> list[Event]:
        return [self._events[eid] for eid in self._order]


def _visible(support: Event, decision: Event) -> bool:
    return happens_before(support.vector_clock, decision.vector_clock)


def audit_decision(trace: Trace, decision_id: str) -> dict[str, Any]:
    """Audit one decision. Returns a closed witness dict."""
    decision = trace.get(decision_id)
    if decision.kind != DECISION:
        raise LightconeError("target is not a decision")

    accepted: list[str] = []
    rejected: list[dict[str, str]] = []
    missing: list[dict[str, str]] = []

    for cite in decision.cites:
        try:
            support = trace.get(cite)
        except LightconeError:
            missing.append({
                "from": decision.event_id,
                "to": cite,
                "reason": "missing_event",
            })
            continue
        if support.kind == HEARTBEAT:
            rejected.append({
                "event_id": support.event_id,
                "reason": "heartbeat_not_execution_evidence",
            })
            missing.append({
                "from": decision.event_id,
                "to": support.event_id,
                "reason": "heartbeat_not_execution_evidence",
            })
            continue
        if not _visible(support, decision):
            rejected.append({
                "event_id": support.event_id,
                "reason": "outside_causal_past",
            })
            missing.append({
                "from": decision.event_id,
                "to": support.event_id,
                "reason": "outside_causal_past",
            })
            continue
        accepted.append(support.event_id)

    missing.sort(key=lambda item: (item["to"], item["reason"]))
    accepted.sort()
    rejected.sort(key=lambda item: item["event_id"])

    witness = {
        "schema_version": SCHEMA,
        "decision_id": decision.event_id,
        "actor": decision.actor,
        "accepted_support": accepted,
        "rejected_support": rejected,
        "minimal_missing_edges": missing,
        "healthy": not missing and not rejected,
        "advisory_only": True,
        "authorization_granted": False,
    }
    witness["witness_sha256"] = witness_digest(witness)
    return validate_witness(witness)


def validate_witness(value: object) -> dict[str, Any]:
    """Fail closed on extra keys, digest mismatch, or a granted-authority claim."""
    if not isinstance(value, dict):
        raise LightconeError("witness must be an object")
    extra = set(value) - set(WITNESS_FIELDS)
    if extra:
        raise LightconeError("extra witness field")
    missing = [field for field in WITNESS_FIELDS if field not in value]
    if missing:
        raise LightconeError("missing witness field")
    if value.get("schema_version") != SCHEMA:
        raise LightconeError("schema mismatch")
    if value.get("authorization_granted") is not False:
        raise LightconeError("cannot grant authorization")
    if value.get("advisory_only") is not True:
        raise LightconeError("witness must stay advisory")
    expected_healthy = not value.get("rejected_support") and not value.get("minimal_missing_edges")
    if value.get("healthy") is not expected_healthy:
        raise LightconeError("healthy flag mismatch")
    if str(value.get("witness_sha256")) != witness_digest(value):
        raise LightconeError("digest mismatch")
    return value


def load_trace(events: object) -> Trace:
    """Build a Trace from a JSON-ready list of event dicts."""
    if not isinstance(events, list):
        raise LightconeError("trace must be a list of events")
    trace = Trace()
    for item in events:
        if not isinstance(item, dict):
            raise LightconeError("event must be an object")
        extra = set(item) - {"event_id", "actor", "kind", "wall_clock", "vector_clock", "cites", "payload"}
        if extra:
            raise LightconeError("extra event field")
        trace.add(
            event_id=item.get("event_id"),
            actor=item.get("actor"),
            kind=item.get("kind"),
            wall_clock=item.get("wall_clock"),
            vector_clock=item.get("vector_clock") or {},
            cites=item.get("cites") or (),
            payload=item.get("payload") or {},
        )
    return trace

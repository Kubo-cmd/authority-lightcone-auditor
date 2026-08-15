"""authority-lightcone-auditor — causal-past authority checks for agent decisions."""

from authority_lightcone.auditor import (
    DECISION,
    HEARTBEAT,
    OBSERVATION,
    SCHEMA,
    TEST_RESULT,
    Event,
    LightconeError,
    Trace,
    audit_decision,
    happens_before,
    witness_bytes,
    witness_digest,
)

__all__ = [
    "DECISION",
    "HEARTBEAT",
    "OBSERVATION",
    "SCHEMA",
    "TEST_RESULT",
    "Event",
    "LightconeError",
    "Trace",
    "audit_decision",
    "happens_before",
    "witness_bytes",
    "witness_digest",
]
__version__ = "0.1.0"

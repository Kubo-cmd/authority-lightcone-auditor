# Contributing

Local repository. GitHub create and visibility changes are a separate governance vote.

1. This library validates in-memory events. Do not add network calls or file writes in the core module.
2. Fail closed on extra fields, digest mismatch, and any authorization_granted claim.
3. Heartbeat freshness is never execution evidence. Wall-clock order is never authority.
4. Add a test for every new builder path or CLI command.
5. Install from this git source. There is no PyPI release.

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest tests/ -q
```

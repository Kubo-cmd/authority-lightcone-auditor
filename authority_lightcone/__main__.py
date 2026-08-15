"""CLI: audit a JSON event list. Adapter only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from authority_lightcone import (
    LightconeError,
    __version__,
    audit_decision,
    load_trace,
)

USAGE = """authority-lightcone-auditor {version}

python3 -m authority_lightcone audit TRACE.json DECISION_ID
python3 -m authority_lightcone --help
""".format(version=__version__)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    if args[0] in ("-V", "--version"):
        print(__version__)
        return 0
    if args[0] != "audit":
        print("unknown command", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    if len(args) != 3:
        print("usage: python3 -m authority_lightcone audit TRACE.json DECISION_ID", file=sys.stderr)
        return 2
    try:
        payload = json.loads(Path(args[1]).read_text(encoding="utf-8"))
        witness = audit_decision(load_trace(payload), args[2])
    except (LightconeError, OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(witness, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

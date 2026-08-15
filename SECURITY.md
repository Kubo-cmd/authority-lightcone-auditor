# Security

This library validates in-memory events. It does not open sockets or write files.

- Treat events and cites as untrusted input.
- `authorization_granted` is always false.
- Install from this local tree. There is no PyPI release.

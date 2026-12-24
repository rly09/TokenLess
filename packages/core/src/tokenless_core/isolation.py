"""Operating-system limits for worker processes, for adapters that need a worker of their own.

A worker that opens untrusted files must run inside `confined` (Windows) and call
`limit_this_process` before it opens the first one (Linux, macOS). See ADR-013.
"""

from tokenless_core.parsers._os_limits import confined, limit_this_process

__all__ = ["confined", "limit_this_process"]

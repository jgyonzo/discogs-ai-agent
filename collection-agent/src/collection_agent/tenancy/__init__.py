"""User contexts (029): the one composition point for per-user state of the
serving runtime. Contract: specs/029-user-context-tenancy-seam/contracts/
user-context.md.

Nothing under `scan/` or `web/` imports this package — it composes over
them (028 "composition, not modification"; guard-tested).
"""

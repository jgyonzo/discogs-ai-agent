"""Sectioned, versioned HTTP API (030; roadmap D2).

One sub-package per section — `scan`, `chat`, `collection` — plus
`platform` for what every section shares. `compose.mount_sectioned_api` is
the single composition point: it mounts the versioned routes on a user
context's existing app (research R1), so each route acts on the same
per-user state as its unversioned twin.

Sections never import each other (guard-tested); only `compose` sees them
all. Contracts: specs/030-sectioned-api-spa-shell/contracts/.
"""

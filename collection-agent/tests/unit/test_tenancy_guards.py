"""029 T031 — structural guards for the tenancy seam (research R11;
contracts/user-context.md §8; spec FR-008, FR-019, FR-024).

Static pins, in the tradition of the secrets audit and the eval read-only
guard: they fail when the seam erodes, long before a behavior test would.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from fastapi.routing import APIRoute
from pydantic import BaseModel

from collection_agent.tenancy.context import PER_USER_FIELDS

from tests.fixtures.tenancy import ALICE, make_two_users

SRC = Path(__file__).resolve().parents[2] / "src" / "collection_agent"
TENANCY = SRC / "tenancy"


def _tree(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"))


def _rel(path: Path) -> str:
    return path.relative_to(SRC).as_posix()


def _imports(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


# -- entry points: only the implicit local user is ever served (FR-008) ---------


def _registry_names(tree: ast.AST) -> set[str]:
    """Names bound to a ContextRegistry(...) construction."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and getattr(node.value.func, "id", None) == "ContextRegistry"
        ):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def test_the_cli_reaches_contexts_only_through_local():
    tree = _tree(SRC / "cli.py")
    names = _registry_names(tree)
    assert names == {"registry"}, "expected exactly one registry in cli.py"

    used = {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id in names
    }
    assert used == {"local", "close"}, (
        f"cli.py uses registry.{sorted(used - {'local', 'close'})} — selecting "
        "a user is only allowed together with authentication (a later feature)"
    )


def test_the_cli_configures_no_user_directory():
    constructions = [
        node
        for node in ast.walk(_tree(SRC / "cli.py"))
        if isinstance(node, ast.Call)
        and getattr(node.func, "id", None) == "ContextRegistry"
    ]
    assert len(constructions) == 1
    keywords = {kw.arg for kw in constructions[0].keywords}
    assert "directory" not in keywords, (
        "a user directory in the CLI would make other users selectable — "
        "this feature ships none"
    )


def test_only_the_cli_imports_the_registry():
    importers = sorted(
        _rel(py)
        for py in SRC.rglob("*.py")
        if TENANCY not in py.parents
        and any(m.startswith("collection_agent.tenancy") for m in _imports(py))
    )
    assert importers == ["cli.py"]


def test_scan_and_web_do_not_know_about_tenancy():
    """Composition, not modification: the per-user apps are built FROM
    scan/ and web/, which must stay unaware of users."""
    offenders = [
        _rel(py)
        for package in ("scan", "web", "snapshot", "tools", "discogs")
        for py in (SRC / package).rglob("*.py")
        if any("tenancy" in m for m in _imports(py))
    ]
    assert offenders == []


# -- no request input selects a user (FR-008, invariant 9) ------------------------

_SELECTOR = re.compile(r"user|tenant|account|owner|impersonat|on_behalf", re.I)


def _request_input_names(route: APIRoute) -> set[str]:
    dependant = route.dependant
    names = {
        param.name
        for group in (
            dependant.path_params,
            dependant.query_params,
            dependant.header_params,
            dependant.cookie_params,
        )
        for param in group
    }
    for param in dependant.body_params:
        names.add(param.name)
        annotation = getattr(param.field_info, "annotation", None)
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            names.update(annotation.model_fields)
    return names


def test_no_route_of_a_users_app_takes_a_user_selector(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    for context in (users.registry.local(), users.registry.get(ALICE)):
        routes = [r for r in context.web_app().routes if isinstance(r, APIRoute)]
        assert len(routes) >= 14  # scan + chat + collection surfaces all present
        for route in routes:
            assert not _SELECTOR.search(route.path), route.path
            offenders = {n for n in _request_input_names(route) if _SELECTOR.search(n)}
            assert not offenders, f"{route.path} takes {sorted(offenders)}"


def test_the_selector_guard_actually_sees_request_inputs(settings, tmp_path):
    """Guard the guard: the walker must find the inputs we know exist."""
    users = make_two_users(settings, tmp_path)
    seen: set[str] = set()
    for route in users.registry.local().web_app().routes:
        if isinstance(route, APIRoute):
            seen |= _request_input_names(route)
    assert {"scan_id", "release_id", "confirm_duplicate", "plan_id", "text", "q",
            "master_id", "photo"} <= seen


# -- per-user values: one composition point, pinned readers (FR-019) ---------------

# Every source file that READS a per-user settings field. Each one receives
# an (effective) settings object by injection; a NEW entry here means some
# code started reaching for a per-user value on its own — check that it is
# handed a user's effective settings, never the deployment's.
PINNED_READERS = {
    "cli.py",  # one-shot commands + serve banner: the implicit local user
    "discogs/client.py",  # personal-token strategy (the secrets-audit site)
    "eval/sources.py",  # owner-only eval tooling (local user)
    "scan/server.py",  # target folder + retention, from the injected settings
    "snapshot/sync.py",  # username fallback, from the injected settings
    "tenancy/context.py",  # the composition point
}


def _per_user_attribute_reads(path: Path) -> set[str]:
    return {
        node.attr
        for node in ast.walk(_tree(path))
        if isinstance(node, ast.Attribute) and node.attr in PER_USER_FIELDS
    }


def test_the_set_of_files_reading_per_user_fields_is_pinned():
    readers = {
        _rel(py) for py in SRC.rglob("*.py") if _per_user_attribute_reads(py)
    }
    assert readers == PINNED_READERS


def test_per_user_fields_are_assigned_only_at_the_composition_point():
    """`effective_settings` is the one place per-user fields are overridden:
    nowhere else may a per-user field be named as an override key."""
    offenders: list[str] = []
    for py in SRC.rglob("*.py"):
        if _rel(py) == "tenancy/context.py":
            continue
        for node in ast.walk(_tree(py)):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in (
                "model_copy",
                "copy",
            ):
                for kw in node.keywords:
                    if kw.arg != "update":
                        continue
                    keys = (
                        [k.value for k in kw.value.keys if isinstance(k, ast.Constant)]
                        if isinstance(kw.value, ast.Dict)
                        else ["<dynamic>"]
                    )
                    if "<dynamic>" in keys or set(keys) & set(PER_USER_FIELDS):
                        offenders.append(f"{_rel(py)}:{node.lineno}")
    assert offenders == []


def test_per_user_fields_all_exist_on_settings():
    from collection_agent.settings import Settings

    assert set(PER_USER_FIELDS) <= set(Settings.model_fields)


# -- one place builds a Discogs client for a user (invariants 6–7) -----------------


def test_tenancy_builds_discogs_clients_at_one_site_with_credential_and_budget():
    sites: list[tuple[str, set[str]]] = []
    for py in TENANCY.rglob("*.py"):
        for node in ast.walk(_tree(py)):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = getattr(func, "attr", None) or getattr(func, "id", None)
            if name == "DiscogsClient":
                sites.append((_rel(py), {kw.arg for kw in node.keywords}))
    assert len(sites) == 1, sites
    path, keywords = sites[0]
    assert path == "tenancy/context.py"
    assert {"auth", "budget"} <= keywords


def test_tenancy_never_unwraps_a_secret():
    """The context layer moves credentials around as opaque strategies; it
    never reads one (the secrets audit pins the three sanctioned sites)."""
    for py in TENANCY.rglob("*.py"):
        assert "get_secret_value" not in py.read_text(encoding="utf-8"), _rel(py)

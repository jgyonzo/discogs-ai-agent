"""CLI: chat / sync / status (contracts/agent-tools.md §6).

Exit codes: 0 success · 1 unexpected error · 2 configuration error
(missing/invalid token) · 3 sync ended partial.

The write-confirmation gate lives HERE, not in the LLM (§4): when a turn
leaves a pending WritePlan on the session, the REPL renders it and prompts
y/N itself; only an interactive "y" executes. `execute_plan` is not an LLM
tool, so unconfirmed writes are unreachable by construction.
"""

from __future__ import annotations

import argparse
import os
import sys

from pydantic import ValidationError
from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn
from rich.table import Table

from collection_agent.models import Completeness, PlanState, SnapshotMeta
from collection_agent.settings import Settings, load_settings
from collection_agent.snapshot.store import SnapshotStore

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CONFIG = 2
EXIT_PARTIAL = 3

console = Console()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="collection_agent",
        description="Conversational agent over your live Discogs collection.",
    )
    sub = parser.add_subparsers(dest="command")
    chat_p = sub.add_parser("chat", help="interactive conversation (default)")
    sync_p = sub.add_parser("sync", help="run/resume the collection sync")
    sync_p.add_argument("--full", action="store_true", help="re-enrich all releases")
    sub.add_parser("status", help="print snapshot state")
    serve_p = sub.add_parser(
        "serve",
        help="serve the collection web page — Scan · Chat · Collection "
        "status/sync — on the LAN (028)",
    )
    serve_p.add_argument("--host", default=None, help="bind address (default: settings)")
    serve_p.add_argument("--port", type=int, default=None, help="port (default: settings)")
    # `scan` stays a fully working alias (022 name; the 027 container CMD)
    scan_p = sub.add_parser("scan", help="alias of serve (022 name, kept for compat)")
    scan_p.add_argument("--host", default=None, help="bind address (default: settings)")
    scan_p.add_argument("--port", type=int, default=None, help="port (default: settings)")
    evds_p = sub.add_parser(
        "eval-dataset",
        help="build the labeled eval image dataset from the snapshot (023)",
    )
    evds_p.add_argument(
        "--limit", type=int, default=None, help="process at most N releases"
    )
    evds_p.add_argument(
        "--images-per-release", type=int, default=None,
        help="download cap per release (default: settings)",
    )
    evds_p.add_argument(
        "--backfill-masters", action="store_true",
        help="add master ids to an already-built dataset (024; metadata "
        "fetches only, no image downloads)",
    )
    evrun_p = sub.add_parser(
        "eval-run",
        help="run the scan-identification eval (023; makes billable vision calls)",
    )
    evrun_p.add_argument(
        # default None so an EXPLICIT --source can be told apart from the
        # resolved default — naming it alongside --replay is a config error
        # (025 FR-006), never a silent precedence rule
        "--source", choices=["discogs", "retained"], default=None,
        help="which labeled dataset to evaluate (default: discogs)",
    )
    evrun_p.add_argument(
        "--limit", type=int, default=None, help="evaluate at most N images"
    )
    evrun_p.add_argument(
        "--replay", metavar="RUN_ID", default=None,
        help="re-run only the search ladder over a prior run's recorded "
        "evidence (025; zero vision calls, no OpenAI key needed)",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
    except ValidationError as exc:
        return _config_env_error(
            ", ".join(str(e["loc"][0]) for e in exc.errors())
        )
    # 029: the token is optional in Settings (deployment settings load
    # without a credential) but every command here acts as the implicit
    # local user, who needs it — same message and exit code as before.
    if settings.discogs_user_token is None:
        return _config_env_error("DISCOGS_USER_TOKEN")

    command = args.command or "chat"
    try:
        if command == "sync":
            return _cmd_sync(settings, full=args.full)
        if command == "status":
            return _cmd_status(settings)
        if command in ("serve", "scan"):
            return _cmd_serve(settings, host=args.host, port=args.port)
        if command == "eval-dataset":
            return _cmd_eval_dataset(
                settings, limit=args.limit,
                images_per_release=args.images_per_release,
                backfill_masters=args.backfill_masters,
            )
        if command == "eval-run":
            return _cmd_eval_run(
                settings, source=args.source, limit=args.limit,
                replay=args.replay,
            )
        return _cmd_chat(settings)
    except KeyboardInterrupt:
        console.print("\n[dim]bye[/dim]")
        return EXIT_OK


def _config_env_error(missing: str) -> int:
    console.print(
        f"[red]configuration error:[/red] missing/invalid env: {missing}. "
        "Set them in the repo-root .env (see collection-agent/README.md)."
    )
    return EXIT_CONFIG


# --- sync -----------------------------------------------------------------


def _run_sync_with_progress(settings: Settings, full: bool) -> SnapshotMeta:
    # imported lazily: keeps `status` cheap and tests patchable
    from collection_agent.discogs.client import DiscogsClient
    from collection_agent.snapshot.sync import run_sync

    store = SnapshotStore(settings.snapshot_path)
    client = DiscogsClient(settings, notify=lambda m: console.print(f"[yellow]{m}[/yellow]"))
    try:
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            tasks: dict[str, int] = {}

            def on_progress(phase: str, done: int, total: int) -> None:
                if phase not in tasks:
                    tasks[phase] = progress.add_task(phase, total=total)
                progress.update(tasks[phase], completed=done, total=total)

            return run_sync(
                client,
                store,
                settings,
                full=full,
                on_progress=on_progress,
                notify=lambda m: console.print(f"[yellow]{m}[/yellow]"),
            )
    finally:
        client.close()


def _cmd_sync(settings: Settings, full: bool) -> int:
    from collection_agent.discogs.client import DiscogsAuthError

    try:
        meta = _run_sync_with_progress(settings, full)
    except DiscogsAuthError as exc:
        console.print(f"[red]{exc}[/red]")
        return EXIT_CONFIG
    _print_meta(meta)
    return EXIT_OK if meta.completeness == Completeness.COMPLETE else EXIT_PARTIAL


def _cmd_status(settings: Settings) -> int:
    store = SnapshotStore(settings.snapshot_path)
    snap = store.load()
    if snap is None:
        console.print("no snapshot — run: [bold]python -m collection_agent sync[/bold]")
        return EXIT_OK
    _print_meta(snap.meta)
    return EXIT_OK


def _print_meta(meta: SnapshotMeta) -> None:
    t = Table(show_header=False, box=None)
    t.add_row("user", meta.username)
    t.add_row("synced_at", meta.synced_at)
    t.add_row("completeness", meta.completeness.value)
    t.add_row("instances", str(meta.instance_count))
    t.add_row("unique releases", str(meta.unique_release_count))
    t.add_row("enriched", str(meta.enriched_count))
    v = meta.collection_value
    t.add_row("value (Discogs est.)", f"min {v.minimum} · median {v.median} · max {v.maximum}")
    if meta.sync_stats.warnings:
        t.add_row("warnings", "\n".join(meta.sync_stats.warnings[:10]))
    console.print(t)


# --- chat -------------------------------------------------------------------


def _build_llm_client(settings: Settings):
    """The real OpenAI client, LangSmith-wrapped only when tracing is
    effective (021 contracts/tracing.md §1): flag AND key present. Any
    other combination returns the plain, unwrapped client — tracing-only
    misconfiguration must never block chat (never EXIT_CONFIG)."""
    from openai import OpenAI

    # the OpenAI SDK only reads os.environ; our key comes from the repo .env
    # via pydantic-settings, so pass it explicitly.
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    if not settings.langsmith_tracing:
        return client
    if settings.langsmith_api_key is None:
        console.print(
            "[dim]tracing enabled but LANGSMITH_API_KEY is not set — "
            "continuing without tracing[/dim]"
        )
        return client

    # Same os.environ mismatch as the OpenAI key above: the langsmith SDK —
    # including the @traceable no-op gate in agent.py — reads only
    # os.environ, while our values come from the repo .env via
    # pydantic-settings (VII(a)). This one-site bridge is the documented
    # transport (research R2). LANGSMITH_PROJECT gets the COMPONENT's
    # project name, never the .env value (that one belongs to agent/).
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.get_secret_value()
    if settings.langsmith_endpoint:
        os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project

    from langsmith.wrappers import wrap_openai

    return wrap_openai(client)


def _build_agent(settings: Settings, store: SnapshotStore):
    from collection_agent.agent import Agent
    from collection_agent.registry import build_registry
    from collection_agent.tools.base import make_base_tools

    registry = build_registry(settings)
    agent = Agent(
        registry=registry,
        model=settings.collection_agent_model,
        llm_client=_build_llm_client(settings),
    )
    for tool in make_base_tools(store, lambda full: _run_sync_with_progress(settings, full)):
        agent.register(tool)
    # shared with the web runtime (028): both register the identical story set
    from collection_agent.tools.registration import register_story_tools

    register_story_tools(agent, settings, store)
    return agent


def _cmd_chat(settings: Settings) -> int:
    if settings.openai_api_key is None:
        console.print(
            "[red]configuration error:[/red] OPENAI_API_KEY is not set (needed for chat)."
        )
        return EXIT_CONFIG

    store = SnapshotStore(settings.snapshot_path)
    snap = store.load()
    if snap is None:
        console.print(
            "[bold]No collection snapshot yet.[/bold] A sync reads your whole "
            "collection from Discogs (minutes-scale, rate-limited)."
        )
        if _ask("Sync now? [y/N] "):
            code = _cmd_sync(settings, full=False)
            if code == EXIT_CONFIG:
                return code
    else:
        age = store.sync_age()
        hours = f"{age.total_seconds() / 3600:.1f}h ago" if age else "unknown"
        console.print(
            f"[dim]snapshot: {snap.meta.instance_count} records · "
            f"{snap.meta.completeness.value} · synced {hours} · "
            f"/refresh to re-sync · /status · /exit[/dim]"
        )

    agent = _build_agent(settings, store)
    console.print("[bold]Ask about your collection[/bold] (es/en):")

    while True:
        try:
            user_text = console.input("[bold cyan]> [/bold cyan]").strip()
        except EOFError:
            return EXIT_OK
        if not user_text:
            continue
        if user_text in ("/exit", "/quit"):
            return EXIT_OK
        if user_text == "/status":
            _cmd_status(settings)
            continue
        if user_text == "/refresh":
            _cmd_sync(settings, full=False)
            continue

        answer = agent.run_turn(user_text)
        # soft_wrap: never insert hard newlines — a wrapped play link (020
        # T018 replay finding) breaks terminal cmd+click URL detection at the
        # line break, silently truncating the playlist to the first line's ids
        console.print(answer, soft_wrap=True)
        _maybe_confirm_pending_plan(agent, settings, store)


def _maybe_confirm_pending_plan(agent, settings: Settings, store: SnapshotStore) -> None:
    """The runtime confirmation gate (FR-019). Renders the plan and prompts
    y/N at the terminal; only 'y' executes. Anything else cancels."""
    session = agent.session
    plan = session.pending_plan
    if plan is None or plan.state != PlanState.PROPOSED:
        return

    t = Table(title=f"Plan: move {len(plan.moves)} record(s)")
    t.add_column("record")
    t.add_column("to folder")
    target = plan.target_folder.name + (" (new)" if plan.target_folder.create else "")
    for m in plan.moves:
        t.add_row(m.display, target)
    console.print(t)

    if not _ask("¿Confirmás? / Confirm? [y/N] "):
        plan.state = PlanState.CANCELLED
        session.pending_plan = None
        console.print("[dim]cancelled — nothing sent to Discogs[/dim]")
        return

    plan.state = PlanState.CONFIRMED
    try:
        from collection_agent.tools.organize import execute_plan
    except ImportError:
        console.print("[red]write path not available in this build[/red]")
        session.pending_plan = None
        return

    results = execute_plan(plan, settings, store)
    session.pending_plan = None
    rt = Table(title="Result")
    rt.add_column("record")
    rt.add_column("outcome")
    for m in results.moves:
        outcome = "[green]ok[/green]" if m.result == "ok" else f"[red]failed[/red]: {m.error}"
        rt.add_row(m.display, outcome)
    console.print(rt)


# --- eval (023) ---------------------------------------------------------------


def _cmd_eval_dataset(
    settings: Settings,
    limit: int | None,
    images_per_release: int | None,
    backfill_masters: bool = False,
) -> int:
    """Build the labeled Discogs-image dataset (contracts/eval-dataset.md §1)
    or, with --backfill-masters, upgrade an existing one with truth master
    ids (024). Local-only, gitignored output; resumable either way."""
    from collection_agent.discogs.client import DiscogsAuthError, DiscogsClient
    from collection_agent.eval.dataset import (
        DatasetError,
        backfill_masters as run_backfill,
        build_dataset,
    )

    store = SnapshotStore(settings.snapshot_path)
    client = DiscogsClient(
        settings, notify=lambda m: console.print(f"[yellow]{m}[/yellow]")
    )
    try:
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            description = (
                "backfilling master ids" if backfill_masters
                else "downloading release images"
            )
            task = progress.add_task(description, total=None)

            def on_progress(done: int, total: int) -> None:
                progress.update(task, completed=done, total=total)

            if backfill_masters:
                stats = run_backfill(
                    client, store, settings, limit=limit,
                    on_progress=on_progress,
                )
            else:
                stats = build_dataset(
                    client, store, settings,
                    limit=limit, images_per_release=images_per_release,
                    on_progress=on_progress,
                )
    except DatasetError as exc:
        console.print(f"[red]{exc}[/red]")
        return EXIT_CONFIG
    except DiscogsAuthError as exc:
        console.print(f"[red]{exc}[/red]")
        return EXIT_CONFIG
    finally:
        client.close()

    if backfill_masters:
        t = Table(show_header=False, box=None)
        t.add_row("dataset", str(settings.eval_dataset_dir))
        t.add_row("masters backfilled", str(stats["backfilled"]))
        t.add_row("already had a master", str(stats["already_have_master"]))
        t.add_row("no master on Discogs", str(stats["no_master"]))
        t.add_row("fetch failed (kept as-is)", str(stats["backfill_failed"]))
        console.print(t)
        return EXIT_OK

    t = Table(show_header=False, box=None)
    t.add_row("dataset", str(settings.eval_dataset_dir))
    t.add_row("releases processed", str(stats["processed"]))
    t.add_row("with images", str(stats["downloaded"]))
    t.add_row("no images on Discogs", str(stats["no_images"]))
    t.add_row("failed (will retry on re-run)", str(stats["failed"]))
    t.add_row("images downloaded", str(stats["images_downloaded"]))
    t.add_row("already done (skipped)", str(stats["skipped_done"]))
    console.print(t)
    console.print(
        "[dim]images are uploader-copyrighted: local use only, never "
        "committed or shared (see NOTICE.txt)[/dim]"
    )
    return EXIT_OK


def _cmd_eval_run(
    settings: Settings,
    source: str | None,
    limit: int | None,
    replay: str | None = None,
) -> int:
    """Run the identification eval (contracts/eval-results.md) or a replay
    (025, amendment-023-eval-results-2). Read-only against Discogs;
    per-image errors are data, not process failure. Replay makes zero
    vision calls, so the OpenAI key gate applies to camera mode only."""
    if replay is not None and source is not None:
        console.print(
            "[red]configuration error:[/red] --replay and --source are "
            "mutually exclusive — a replay's input is the prior run."
        )
        return EXIT_CONFIG
    source = source or "discogs"

    if replay is None and settings.openai_api_key is None:
        console.print(
            "[red]configuration error:[/red] OPENAI_API_KEY is not set "
            "(needed for photo evidence extraction)."
        )
        return EXIT_CONFIG

    from collection_agent.discogs.client import DiscogsAuthError, DiscogsClient
    from collection_agent.eval.harness import run_eval, run_replay
    from collection_agent.eval.sources import SourceError

    client = DiscogsClient(
        settings, notify=lambda m: console.print(f"[yellow]{m}[/yellow]")
    )
    try:
        if replay is not None:
            run_dir, summary = run_replay(
                discogs_client=client,
                settings=settings,
                replay_of=replay,
                limit=limit,
                notify=lambda m: console.print(f"[dim]{m}[/dim]"),
            )
        else:
            run_dir, summary = run_eval(
                llm_client=_build_llm_client(settings),
                discogs_client=client,
                settings=settings,
                source=source,
                limit=limit,
                notify=lambda m: console.print(f"[dim]{m}[/dim]"),
            )
    except SourceError as exc:
        console.print(f"[red]{exc}[/red]")
        return EXIT_CONFIG
    except DiscogsAuthError as exc:
        console.print(f"[red]{exc}[/red]")
        return EXIT_CONFIG
    finally:
        client.close()

    _print_eval_summary(summary)
    console.print(f"[dim]results: {run_dir}[/dim]")
    return EXIT_OK


def _print_eval_summary(summary) -> None:
    def pct(v: float | None) -> str:
        return "n/a" if v is None else f"{v * 100:.1f}%"

    t = Table(title=f"Eval {summary.run_id}")
    t.add_column("metric")
    t.add_column("value")
    if summary.replay_of:
        # 025: provenance first — a replay measures the ladder, not vision
        t.add_row("replay of", summary.replay_of)
    t.add_row("images", str(summary.images_total))
    t.add_row("evaluated", str(summary.evaluated))
    t.add_row("identification rate", pct(summary.identification_rate))
    t.add_row("top-1 rate", pct(summary.top1_rate))
    # 024: practical bracket beside the strict headline, never instead of it
    t.add_row(
        "practical rate (incl. same-master)", pct(summary.practical_rate)
    )
    t.add_row(
        "miss split (same-master / different / unknown)",
        f"{summary.misses_same_master} / {summary.misses_different} / "
        f"{summary.misses_master_unknown}",
    )
    t.add_row(
        "hits by rung",
        ", ".join(f"{k}={v}" for k, v in summary.hits_by_rung.items()) or "—",
    )
    t.add_row("no evidence", str(summary.no_evidence))
    t.add_row(
        "errors",
        ", ".join(f"{k}={v}" for k, v in summary.errors_by_kind.items())
        or str(summary.errors),
    )
    if summary.source == "retained":
        t.add_row("unlabeled (not scored)", str(summary.unlabeled))
    t.add_row("billable vision calls", str(summary.vision_calls))
    if summary.limited:
        t.add_row("limited", "yes (--limit)")
    console.print(t)


# --- serve (022 scan → 028 web page) -----------------------------------------


def _lan_urls(port: int) -> list[str]:
    """Best-effort LAN URLs for the startup banner (stdlib only)."""
    import socket

    hosts: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))  # no traffic sent — routing lookup only
            hosts.append(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    hosts.append("localhost")
    return [f"http://{h}:{port}/" for h in dict.fromkeys(hosts)]


def _print_web_app_notice(settings: Settings, port: int) -> None:
    """030: where the new app is, or how to build it. Written to STDERR so
    the pinned stdout banner (029 characterization) stays byte-identical."""
    from rich.console import Console

    from collection_agent.api.static import MOUNT_PATH, web_app_available

    err = Console(stderr=True)
    if web_app_available(settings.web_app_dir):
        err.print("New app (conversation-first):")
        for url in _lan_urls(port):
            err.print(f"  [bold green]{url.rstrip('/')}{MOUNT_PATH}/[/bold green]")
    else:
        err.print(
            "[dim]new app not built — run `npm run build` in collection-web/ "
            f"to serve it at {MOUNT_PATH}/[/dim]"
        )


def _cmd_serve(settings: Settings, host: str | None, port: int | None) -> int:
    """Serve the collection web page (contracts/web-ui-api.md; scan-api.md
    for the Scan tab). Write gates are the owner's taps on the page — the
    vision/search pipeline can only propose candidates (022 research R9),
    and chat's move plans execute only via the explicit confirm endpoint
    (028 delta 12). The OPENAI_API_KEY gate covers vision AND chat."""
    if settings.openai_api_key is None:
        console.print(
            "[red]configuration error:[/red] OPENAI_API_KEY is not set "
            "(needed for photo evidence extraction and chat)."
        )
        return EXIT_CONFIG

    from collection_agent.discogs.client import DiscogsAuthError
    from collection_agent.tenancy.context import UserActivationError
    from collection_agent.tenancy.registry import ContextRegistry

    bind_host = host if host is not None else settings.scan_host
    bind_port = port if port is not None else settings.scan_port

    # 029: the serving runtime is composed through the implicit local
    # user's context (contracts/user-context.md). Same gates, same order,
    # same messages as before: activation IS the old startup validation
    # (identity -> username -> live folder check), and the LLM client is
    # still built lazily, after the Discogs checks.
    registry = ContextRegistry(
        settings,
        llm_client_factory=lambda: _build_llm_client(settings),
        notify=lambda m: console.print(f"[yellow]{m}[/yellow]"),
    )
    try:
        ctx = registry.local()
        try:
            ctx.activate()
        except DiscogsAuthError as exc:
            console.print(f"[red]{exc}[/red]")
            return EXIT_CONFIG
        except UserActivationError as exc:
            if exc.code == "scan_folder_missing":
                # never trust the snapshot for writes: the target folder was
                # validated live
                console.print(
                    f"[red]configuration error:[/red] collection folder id "
                    f"{settings.scan_target_folder_id} does not exist on "
                    f"Discogs (folders: "
                    f"{', '.join(f'{i}={n}' for i, n in sorted(exc.folders.items()))}). "
                    "Set COLLECTION_AGENT_SCAN_FOLDER_ID to one of them."
                )
            else:
                console.print("[red]could not resolve the Discogs username[/red]")
            return EXIT_CONFIG

        app = ctx.web_app()
        folder_id = settings.scan_target_folder_id

        console.print(
            f"[bold]Collection page[/bold] — Scan · Chat · Collection. Adds go "
            f"to folder '{ctx.folders[folder_id]}' ({folder_id}) of "
            f"[bold]{ctx.username}[/bold]."
        )
        console.print("Open on your phone (same Wi-Fi):")
        for url in _lan_urls(bind_port):
            console.print(f"  [bold green]{url}[/bold green]")
        console.print(
            f"[dim]session journal: {ctx.scan_session.journal.path} · "
            "Ctrl-C to stop[/dim]"
        )

        _print_web_app_notice(settings, bind_port)

        import uvicorn

        uvicorn.run(app, host=bind_host, port=bind_port, log_level="warning")
    finally:
        registry.close()
    return EXIT_OK


def _ask(prompt: str) -> bool:
    try:
        return console.input(prompt).strip().lower() in ("y", "yes", "s", "si", "sí")
    except EOFError:
        return False


if __name__ == "__main__":
    sys.exit(main())

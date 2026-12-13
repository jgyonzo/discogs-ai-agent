"""Serve the built `collection-web` app at /app/ (contracts/web-app.md §2).

The backend reads only a BUILD OUTPUT directory named by configuration —
no import and no source dependency on the other component. Absent build ⇒
nothing is mounted and every existing route behaves as before.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse

from collection_agent.api.errors import error_response

MOUNT_PATH = "/app"
# always revalidated: the shell entry points
NO_CACHE = ("index.html", "manifest.webmanifest", "sw.js", "registerSW.js")
NO_CACHE_HEADERS = {"Cache-Control": "no-cache"}
IMMUTABLE_HEADERS = {"Cache-Control": "public, max-age=31536000, immutable"}


def web_app_available(web_app_dir: Path) -> bool:
    return (web_app_dir / "index.html").is_file()


def mount_web_app(app: FastAPI, web_app_dir: Path) -> bool:
    """Mount the app if it was built. Returns whether it was mounted."""
    if not web_app_available(web_app_dir):
        return False
    root = web_app_dir.resolve()
    index = root / "index.html"

    def _serve(path: str):
        if path.startswith("api/"):  # never shadow the API namespace
            return error_response(404, "not_found", "No such resource.")
        candidate = (root / path).resolve() if path else index
        inside = candidate == root or root in candidate.parents
        if inside and candidate.is_file():
            name = candidate.name
            if name in NO_CACHE or name.startswith("workbox-"):
                return FileResponse(candidate, headers=NO_CACHE_HEADERS)
            if "assets" in candidate.relative_to(root).parts:
                return FileResponse(candidate, headers=IMMUTABLE_HEADERS)
            return FileResponse(candidate)
        if Path(path).suffix:
            # a file that is not there (e.g. a chunk of an older build) is
            # missing, not the shell — the app then asks for a reload
            return error_response(404, "not_found", "No such resource.")
        # SPA fallback: an in-app address, not a file
        return FileResponse(index, media_type="text/html", headers=NO_CACHE_HEADERS)

    def app_root():
        return RedirectResponse(url=f"{MOUNT_PATH}/")

    def app_index():
        return _serve("")

    def app_path(path: str):
        return _serve(path)

    app.add_api_route(MOUNT_PATH, app_root, methods=["GET"], include_in_schema=False)
    app.add_api_route(
        f"{MOUNT_PATH}/", app_index, methods=["GET"], include_in_schema=False
    )
    app.add_api_route(
        f"{MOUNT_PATH}/{{path:path}}", app_path, methods=["GET"],
        include_in_schema=False,
    )
    return True

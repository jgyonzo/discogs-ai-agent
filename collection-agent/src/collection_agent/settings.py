"""Env-driven configuration (Constitution VII(a): no hardcoded runtime values).

Every model id, path, threshold, and identity string the runtime uses comes
from here — sourced from the environment / repo-root `.env` via
pydantic-settings. The Discogs token is a secret: it must never be logged,
echoed, or persisted to the snapshot.

Per-user fields (029): a handful of fields below belong to ONE user rather
than to the deployment — `tenancy.context.PER_USER_FIELDS` is the
authoritative list. As loaded from the environment they describe the
implicit local user; a user context for anyone else carries an effective
copy with those fields overridden (contracts/user-context.md §4).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# component root = collection-agent/ (this file lives in src/collection_agent/)
_COMPONENT_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _COMPONENT_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # repo-root .env is the project-standard secret location; a
        # component-local .env (if present) takes precedence.
        env_file=(str(_REPO_ROOT / ".env"), str(_COMPONENT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Discogs ---
    # The implicit local user's credential (029): optional HERE so the
    # deployment settings load without one (contexts for other users carry
    # their own credential strategy) — the CLI still requires it for every
    # command and exits with the configuration code when it is absent.
    discogs_user_token: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("DISCOGS_USER_TOKEN", "DISCOGS_TOKEN"),
    )
    discogs_username: str | None = Field(default=None, alias="DISCOGS_USERNAME")
    user_agent: str = Field(
        default="DiscogsCollectionAgent/0.1 +https://github.com/jgyonzo/genai-pathway-final-project-yonzo",
        validation_alias=AliasChoices("COLLECTION_AGENT_USER_AGENT", "DISCOGS_USER_AGENT"),
    )
    discogs_base_url: str = Field(
        default="https://api.discogs.com", alias="DISCOGS_BASE_URL"
    )
    # human-facing site, not the API — release_page_url (019) builds
    # listing release_url fields from it
    discogs_web_base_url: str = Field(
        default="https://www.discogs.com", alias="DISCOGS_WEB_BASE_URL"
    )

    # --- YouTube play links (020) ---
    # human-facing site for tool-built play links (youtube_links.py builds
    # them); the agent never calls YouTube — it only emits URLs the user
    # opens in a browser
    youtube_web_base_url: str = Field(
        default="https://www.youtube.com", alias="YOUTUBE_WEB_BASE_URL"
    )
    # observed play-link capacity; requests above it are chunked
    youtube_playlist_max_ids: int = Field(
        default=50, alias="YOUTUBE_PLAYLIST_MAX_IDS"
    )

    # --- LLM ---
    collection_agent_model: str = Field(
        default="gpt-4o-mini", alias="COLLECTION_AGENT_MODEL"
    )
    openai_api_key: SecretStr | None = Field(default=None, alias="OPENAI_API_KEY")

    # --- LangSmith tracing (021) ---
    # All optional: absent env ⇒ tracing is a strict no-op (contract
    # specs/021-langsmith-tracing/contracts/tracing.md §1). The flag/key/
    # endpoint reuse the repo-standard LANGSMITH_* names already in the
    # repo-root .env; the project name is deliberately a DEDICATED var —
    # LANGSMITH_PROJECT in .env belongs to the agent/ component, and
    # inheriting it would interleave both components' traces in one
    # LangSmith project (research R2).
    langsmith_tracing: bool = Field(default=False, alias="LANGSMITH_TRACING")
    langsmith_api_key: SecretStr | None = Field(
        default=None, alias="LANGSMITH_API_KEY"
    )
    langsmith_endpoint: str | None = Field(
        default=None, alias="LANGSMITH_ENDPOINT"
    )
    langsmith_project: str = Field(
        default="discogs-collection-agent",
        alias="COLLECTION_AGENT_LANGSMITH_PROJECT",
    )

    # --- Snapshot ---
    snapshot_path: Path = Field(
        default=_COMPONENT_ROOT / "data" / "snapshot.json", alias="SNAPSHOT_PATH"
    )

    # --- User contexts (029) ---
    # Root of the per-user data directories (<users_dir>/<user_id>/…) for
    # every user OTHER than the implicit local one, whose files stay at the
    # paths above. Defaults under <component>/data/ so the gitignore rule,
    # the image build-context exclusion and the 027 bind mount cover it
    # (guard-tested). Unused until a feature serves a second user.
    users_dir: Path = Field(
        default=_COMPONENT_ROOT / "data" / "users",
        alias="COLLECTION_AGENT_USERS_DIR",
    )

    # --- New web app (030) ---
    # BUILD OUTPUT directory of the `collection-web` component, served at
    # /app/ when it contains an index.html; absent ⇒ nothing is mounted and
    # the server behaves exactly as before (contracts/web-app.md §2).
    # Deployment configuration, not a per-user value.
    web_app_dir: Path = Field(
        default=_REPO_ROOT / "collection-web" / "dist",
        alias="COLLECTION_AGENT_WEB_APP_DIR",
    )

    # --- Phone record scan (022) ---
    # vision-capable model for photo evidence extraction; separate knob from
    # the chat loop's collection_agent_model so each can be repointed alone
    collection_agent_vision_model: str = Field(
        default="gpt-4o-mini", alias="COLLECTION_AGENT_VISION_MODEL"
    )
    scan_host: str = Field(default="0.0.0.0", alias="COLLECTION_AGENT_SCAN_HOST")
    scan_port: int = Field(default=8022, alias="COLLECTION_AGENT_SCAN_PORT")
    # target collection folder for adds (1 = Uncategorized); validated live
    # against GET /users/{u}/collection/folders at scan-server startup
    scan_target_folder_id: int = Field(
        default=1, alias="COLLECTION_AGENT_SCAN_FOLDER_ID"
    )
    scan_candidates_max: int = Field(
        default=8, alias="COLLECTION_AGENT_SCAN_CANDIDATES_MAX"
    )
    scan_max_image_bytes: int = Field(
        default=10_485_760, alias="COLLECTION_AGENT_SCAN_MAX_IMAGE_BYTES"
    )
    # hard cap on one vision call (addendum 2 FR-023): an abandoned/hung
    # provider call must not run unbounded after the owner re-scans
    scan_vision_timeout_s: float = Field(
        default=45.0, alias="COLLECTION_AGENT_SCAN_VISION_TIMEOUT_S"
    )
    scan_journal_dir: Path = Field(
        default=_COMPONENT_ROOT / "data" / "scan-sessions",
        alias="COLLECTION_AGENT_SCAN_JOURNAL_DIR",
    )
    # catno-rung fetch depth (024 FR-001): Discogs catno search
    # substring-matches, so short catnos drown under longer neighbors
    # (measured: "SUB 15" behind "SUB 150/152"); the deeper single page is
    # fetched so the exact-catno re-rank can surface them. Catno rung ONLY.
    scan_catno_search_depth: int = Field(
        default=50, alias="COLLECTION_AGENT_SCAN_CATNO_SEARCH_DEPTH"
    )
    # on-demand master-versions fetch (026): per_page of the SINGLE versions
    # request = display cap of the "other pressings" list. Deliberately
    # distinct from scan_candidates_max — that knob tunes identification
    # precision, this one tunes an owner-invoked browse list.
    scan_versions_max: int = Field(
        default=25, alias="COLLECTION_AGENT_SCAN_VERSIONS_MAX"
    )
    # matching (031, contracts/scan-matching.md §9): the most Discogs
    # requests ONE scan may make — searches and track-list fetches
    # together. A scan whose first search fits makes one; the rest is
    # recovery from a misread value. When reached, the scan returns what
    # it has.
    scan_search_budget: int = Field(
        default=8, ge=1, alias="COLLECTION_AGENT_SCAN_SEARCH_BUDGET"
    )
    # how many releases a scan may fetch to compare the tracks read from
    # the photo with a release's track list before deciding that a result
    # whose title differs is a different record (§3)
    scan_tracklist_checks_max: int = Field(
        default=1, ge=0, alias="COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX"
    )

    # --- Scan identification eval (023) ---
    # All three eval directories default under <component>/data/ so the
    # repo-root gitignore `data/` rule keeps uploader-copyrighted images
    # out of git (contracts/eval-dataset.md §4; guard-tested).
    eval_dataset_dir: Path = Field(
        default=_COMPONENT_ROOT / "data" / "eval" / "discogs-images",
        alias="COLLECTION_AGENT_EVAL_DATASET_DIR",
    )
    # per-release download cap; secondary images (back covers, labels) are
    # preferred over the primary front cover (FR-003)
    eval_images_per_release: int = Field(
        default=2, alias="COLLECTION_AGENT_EVAL_IMAGES_PER_RELEASE"
    )
    eval_results_dir: Path = Field(
        default=_COMPONENT_ROOT / "data" / "eval" / "runs",
        alias="COLLECTION_AGENT_EVAL_RESULTS_DIR",
    )
    # opt-in retention of uploaded scan photos (FR-007): OFF by default —
    # with the flag off the scan server behavior is byte-identical to 022
    scan_retain_photos: bool = Field(
        default=False, alias="COLLECTION_AGENT_SCAN_RETAIN_PHOTOS"
    )
    scan_retention_dir: Path = Field(
        default=_COMPONENT_ROOT / "data" / "eval" / "scan-photos",
        alias="COLLECTION_AGENT_SCAN_RETENTION_DIR",
    )

    # --- Rate limiting ---
    rate_limit_floor: int = Field(default=2, alias="RATE_LIMIT_FLOOR")

    # --- Rarity thresholds (research R9; surfaced in every rarity answer) ---
    rarity_max_for_sale: int = Field(default=2, alias="RARITY_MAX_FOR_SALE")
    rarity_want_have_ratio: float = Field(default=2.0, alias="RARITY_WANT_HAVE_RATIO")
    rarity_min_have: int = Field(default=10, alias="RARITY_MIN_HAVE")

    # --- Answer shaping ---
    filter_result_limit: int = Field(default=50, alias="FILTER_RESULT_LIMIT")
    # listing display cap: longer titles are truncated with an ellipsis in
    # listing payloads (table width + token economy; matching is unaffected)
    listing_title_max_chars: int = Field(
        default=70, alias="LISTING_TITLE_MAX_CHARS"
    )


def load_settings() -> Settings:
    """Load settings; raises pydantic ValidationError if required vars missing."""
    return Settings()  # type: ignore[call-arg]

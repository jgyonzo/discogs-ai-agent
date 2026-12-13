"""030 T017: serving the built app at /app/ (contracts/web-app.md §2)."""

import pytest

from tests.fixtures.sectioned import make_sectioned


@pytest.fixture()
def built(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<!doctype html><title>app</title>")
    (root / "assets" / "index-abc123.js").write_text("console.log(1)")
    (root / "manifest.webmanifest").write_text("{}")
    (root / "sw.js").write_text("// worker")
    (root / "icon.png").write_bytes(b"png")
    (tmp_path / "secret.txt").write_text("outside the build")
    return root


def test_absent_build_mounts_nothing_and_changes_nothing(settings, tmp_path):
    sx = make_sectioned(settings, web_app_dir=tmp_path / "nope")
    assert sx.client.get("/app/").status_code == 404
    assert sx.client.get("/app", follow_redirects=False).status_code == 404
    assert "tab-scan" in sx.client.get("/").text
    assert sx.client.get("/api/health").status_code == 200


def test_index_assets_and_cache_headers(settings, built):
    client = make_sectioned(settings, web_app_dir=built).client
    index = client.get("/app/")
    assert index.status_code == 200 and "<title>app</title>" in index.text
    assert index.headers["cache-control"] == "no-cache"
    asset = client.get("/app/assets/index-abc123.js")
    assert asset.status_code == 200
    assert "immutable" in asset.headers["cache-control"]
    for name in ("manifest.webmanifest", "sw.js"):
        assert client.get(f"/app/{name}").headers["cache-control"] == "no-cache"
    assert client.get("/app/icon.png").content == b"png"
    redirect = client.get("/app", follow_redirects=False)
    assert redirect.status_code in (302, 307)
    assert redirect.headers["location"] == "/app/"


def test_in_app_addresses_fall_back_to_the_shell(settings, built):
    client = make_sectioned(settings, web_app_dir=built).client
    resp = client.get("/app/cuenta")
    assert resp.status_code == 200 and "<title>app</title>" in resp.text
    assert resp.headers["cache-control"] == "no-cache"


def test_a_missing_built_file_is_missing_not_the_shell(settings, built):
    # a chunk of an older build must fail cleanly so the app can ask to reload
    client = make_sectioned(settings, web_app_dir=built).client
    resp = client.get("/app/assets/old-chunk-abc123.js")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_it_never_serves_a_file_outside_the_build(settings, built):
    client = make_sectioned(settings, web_app_dir=built).client
    for path in ("/app/../secret.txt", "/app/%2e%2e/secret.txt", "/app/assets/../../secret.txt"):
        assert "outside the build" not in client.get(path).text


def test_it_shadows_neither_the_existing_page_nor_the_api(settings, built):
    client = make_sectioned(settings, web_app_dir=built).client
    assert "tab-scan" in client.get("/").text
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/platform/v1/me").status_code == 200
    assert client.get("/app/api/anything").status_code == 404

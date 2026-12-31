"""Tests for single-domain SPA serving and reverse-proxy header handling (Phase 8O.7)."""

from __future__ import annotations

from app import create_app
from app.config import Config


def test_single_domain_spa_serving_and_api_isolation(tmp_path):
    """When FRONTEND_DIST_DIR is configured, serve SPA routes and static files without intercepting /api/*."""
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>AI Study Pal SPA</body></html>", encoding="utf-8")
    (assets_dir / "main.js").write_text("console.log('ok');", encoding="utf-8")

    class SpaTestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = ""
        FRONTEND_DIST_DIR = str(dist_dir)
        TRUST_PROXY_HEADERS = True

    app = create_app(SpaTestConfig)
    client = app.test_client()

    root_res = client.get("/")
    assert root_res.status_code == 200
    assert b"AI Study Pal SPA" in root_res.data

    route_res = client.get("/dashboard/settings")
    assert route_res.status_code == 200
    assert b"AI Study Pal SPA" in route_res.data

    asset_res = client.get("/assets/main.js")
    assert asset_res.status_code == 200
    assert b"console.log('ok');" in asset_res.data

    api_health = client.get("/api/health")
    assert api_health.status_code == 200
    assert api_health.get_json()["status"] == "ok"

    api_missing = client.get("/api/does-not-exist")
    assert api_missing.status_code == 404
    assert api_missing.get_json() == {"error": "Not found."}


def test_local_dev_without_frontend_dist_preserves_default_behavior():
    """Without FRONTEND_DIST_DIR, Flask does not register a root catch-all route."""

    class LocalDevConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = ""
        FRONTEND_DIST_DIR = ""
        TRUST_PROXY_HEADERS = False

    app = create_app(LocalDevConfig)
    client = app.test_client()

    assert client.get("/").status_code == 404
    assert client.get("/api/health").status_code == 200


def test_proxy_fix_honors_forwarded_proto_when_enabled():
    """ProxyFix resolves https scheme from X-Forwarded-Proto when TRUST_PROXY_HEADERS=true."""

    class ProxyConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = ""
        TRUST_PROXY_HEADERS = True

    app = create_app(ProxyConfig)

    @app.route("/api/test-scheme")
    def _scheme():
        from flask import request

        return {"scheme": request.scheme, "remote_addr": request.remote_addr}

    client = app.test_client()
    res = client.get(
        "/api/test-scheme",
        headers={"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.10"},
    )
    assert res.status_code == 200
    assert res.get_json() == {"scheme": "https", "remote_addr": "203.0.113.10"}

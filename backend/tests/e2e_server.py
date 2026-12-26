"""Serve built frontend and API with isolated E2E storage."""
import gzip
import logging
import os
import sys
import tempfile
from pathlib import Path

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["AI_PROVIDER"] = "local"
os.environ["ENABLE_LOCAL_EMBEDDINGS"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flask import jsonify, request, send_from_directory
from flask_migrate import upgrade
from sqlalchemy import inspect
from sqlalchemy.engine import make_url

from app import create_app
from app.config import Config
from app.extensions import db
from app.services import ai_service
from app.services.email_service import get_memory_outbox


def main():
    with tempfile.TemporaryDirectory(prefix="study-pal-e2e-") as directory:
        temporary = Path(directory)
        url = os.getenv("STUDY_PAL_E2E_POSTGRES_URL")
        if url:
            parsed = make_url(url)
            if parsed.get_backend_name() != "postgresql" or not (parsed.database or "").startswith("study_pal_test_"):
                raise RuntimeError("E2E requires an empty dedicated study_pal_test_ database.")
        else:
            url = "sqlite:///" + (temporary / "e2e.sqlite").as_posix()

        class E2EConfig(Config):
            TESTING = True
            SECRET_KEY = "isolated-e2e-test-secret"
            SQLALCHEMY_DATABASE_URI = url
            UPLOAD_FOLDER = str(temporary / "uploads")
            AVATAR_UPLOAD_FOLDER = str(temporary / "avatars")
            WTF_CSRF_ENABLED = True
            RATELIMIT_ENABLED = False
            SESSION_COOKIE_SECURE = False

        ai_service._call_gemini_rag = lambda query, evidence: "Mock provider answer with source evidence."
        app = create_app(E2EConfig)

        @app.route("/api/test/inbox", methods=["GET"])
        def test_inbox():
            recipient = request.args.get("email")
            messages = get_memory_outbox().get_messages(recipient)
            return jsonify(
                {
                    "messages": [
                        {
                            "to": msg.to,
                            "subject": msg.subject,
                            "text_body": msg.text_body,
                            "html_body": msg.html_body,
                            "sent_at": msg.sent_at.isoformat(),
                        }
                        for msg in messages
                    ]
                }
            )
        backend = Path(__file__).resolve().parents[1]
        with app.app_context():
            if inspect(db.engine).get_table_names():
                raise RuntimeError("E2E database must be empty.")
            upgrade(directory=str(backend / "migrations"))

        dist = backend.parent / "frontend" / "dist"
        if not (dist / "index.html").is_file():
            raise RuntimeError("Build the frontend before running E2E tests.")

        @app.after_request
        def static_asset_headers(response):
            # Match production Nginx asset delivery for meaningful Lighthouse
            # measurements. Never compress private API responses.
            if request.path.startswith("/assets/") and response.status_code == 200:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                if response.mimetype in ("text/css", "text/javascript", "application/javascript"):
                    response.vary.add("Accept-Encoding")
                    if request.accept_encodings["gzip"] > 0:
                        response.direct_passthrough = False
                        contents = response.get_data()
                        if len(contents) >= 1024:
                            response.set_data(gzip.compress(contents))
                            response.headers["Content-Encoding"] = "gzip"
                            response.headers.pop("ETag", None)
            return response

        @app.route("/")
        @app.route("/<path:page>")
        def frontend(page=""):
            if page.startswith("assets/"):
                return send_from_directory(dist, page)
            return send_from_directory(dist, page if (dist / page).is_file() else "index.html")

        logging.getLogger("werkzeug").setLevel(logging.WARNING)
        app.run(host="127.0.0.1", port=int(os.getenv("STUDY_PAL_E2E_PORT", "5188")), debug=False, use_reloader=False)


if __name__ == "__main__":
    main()

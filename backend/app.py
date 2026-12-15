"""Flask application entrypoint and global JSON error handlers."""

from pathlib import Path
import sys

_BACKEND_DIR = str(Path(__file__).resolve().parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from flask import Flask, Response, jsonify

from config import Config
from routes import api_bp
from util import ApiError


def create_app() -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.json.sort_keys = False
    app.register_blueprint(api_bp)

    @app.errorhandler(ApiError)
    def handle_api_error(exc: ApiError) -> tuple[Response, int]:
        return jsonify({"error": exc.message}), exc.status_code

    @app.errorhandler(400)
    def handle_bad_request(_exc: Exception) -> tuple[Response, int]:
        return jsonify({"error": "Bad request."}), 400

    @app.errorhandler(404)
    def handle_not_found(_exc: Exception) -> tuple[Response, int]:
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc: Exception) -> tuple[Response, int]:
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(415)
    def handle_unsupported_media_type(_exc: Exception) -> tuple[Response, int]:
        return jsonify({"error": "Content-Type must be application/json."}), 415

    @app.errorhandler(500)
    def handle_internal_error(_exc: Exception) -> tuple[Response, int]:
        return jsonify({"error": "Internal server error."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host=Config.FLASK_HOST,
        port=Config.FLASK_PORT,
        debug=Config.FLASK_DEBUG,
    )

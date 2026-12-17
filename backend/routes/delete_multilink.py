from flask import Blueprint, request, jsonify, current_app
import os, shutil, re
from config import USUARIOS_DIR

delete_bp = Blueprint("delete_bp", __name__)

BASE_DIR = USUARIOS_DIR

SLUG_RE = re.compile(r'^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])$')


def _is_authorized() -> bool:
    secret = current_app.config.get("API_SECRET")
    if not secret:
        return False
    auth = request.headers.get("Authorization", "")
    api_key = request.headers.get("X-API-Key", "")
    return auth == f"Bearer {secret}" or api_key == secret


@delete_bp.route("/multilinks/<slug>", methods=["DELETE", "OPTIONS"])
def delete_multilink(slug):
    # Preflight CORS (lo maneja Flask-CORS, pero respondemos 204 por claridad)
    if request.method == "OPTIONS":
        return ("", 204)

    if not _is_authorized():
        return jsonify({"error": "unauthorized"}), 401

    # Validación de slug
    if not SLUG_RE.match(slug or ""):
        return jsonify({"error": "slug_invalido"}), 400

    # Construcción segura de ruta: evita path traversal
    target = os.path.realpath(os.path.join(BASE_DIR, slug))
    base_real = os.path.realpath(BASE_DIR)
    if not target.startswith(base_real + os.sep):
        return jsonify({"error": "ruta_insegura"}), 400

    if not os.path.exists(target):
        return jsonify({"ok": True, "deleted": slug, "note": "folder_not_found"}), 200

    try:
        shutil.rmtree(target)
        return jsonify({"ok": True, "deleted": slug}), 200
    except PermissionError as e:
        return jsonify({"error": "permission_denied", "detail": str(e)}), 500
    except Exception as e:
        return jsonify({"error": "server_error", "detail": str(e)}), 500

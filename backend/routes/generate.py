from flask import Blueprint, request, jsonify, current_app

from utils.generator import generar_pagina, sanitize_slug

generate_bp = Blueprint('generate', __name__)


@generate_bp.route('/generar', methods=['POST'])
def generar():
    token = request.headers.get('Authorization', '')
    expected_token = f"Bearer {current_app.config['API_SECRET']}"
    if token != expected_token:
        return jsonify({"error": "No autorizado"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Cuerpo JSON inválido"}), 400

    url = data.get("url")
    plantilla = data.get("plantilla", "plantilla_comercial")

    if not url:
        return jsonify({"error": "Datos incompletos: falta 'url'"}), 400

    ok, error_msg = generar_pagina(data, plantilla)

    if ok:
        slug = sanitize_slug(url)
        url_generada = f"https://{slug}.gibracompany.com"
        return jsonify({"url": url_generada, "slug": slug})

    status = 400 if error_msg and "inválido" in error_msg.lower() else 500
    return jsonify({"error": error_msg or "Error al generar la página"}), status

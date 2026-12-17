import logging
import os
import re
import shutil
import time
import uuid
from urllib.parse import urlparse

from jinja2 import Environment, select_autoescape
from markupsafe import Markup

from config import TEMPLATES_DIR, USUARIOS_DIR

logger = logging.getLogger(__name__)

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])?$")
PLANTILLAS_VALIDAS = {
    "plantilla_comercial",
    "plantilla_mosaico",
    "plantilla_tarjeta",
    "plantilla_ejecutiva",
    "plantilla_bento",
    "plantilla_minimal",
    "plantilla_catalogo",
}

_jinja_env = Environment(
    autoescape=select_autoescape(["html", "xml"], default_for_string=True, default=True)
)

_BOTON_TPL = _jinja_env.from_string(
    """
<a class="boton rastreo" data-nombre="{{ texto }}" {% if fecha_inicio %}data-start="{{ fecha_inicio }}"{% endif %} {% if fecha_fin %}data-end="{{ fecha_fin }}"{% endif %} href="{{ url }}" target="_blank" rel="noopener noreferrer" style="text-decoration: none; {{ extra_style }} color: {{ text_color }}; margin-bottom: 15px;">
    {% if icono %}<i class="bi {{ icono }}" style="color: {{ icon_color }};"></i>{% endif %}
    <span>{{ texto }}</span>
</a>"""
)

_LEAD_MAGNET_TPL = _jinja_env.from_string(
    """
<a href="#" role="button" class="boton rastreo lead-magnet-btn" data-nombre="{{ texto }}" data-target-url="{{ url }}" data-slug="{{ slug }}" {% if fecha_inicio %}data-start="{{ fecha_inicio }}"{% endif %} {% if fecha_fin %}data-end="{{ fecha_fin }}"{% endif %} style="text-decoration: none; {{ extra_style }} color: {{ text_color }}; margin-bottom: 15px;">
    {% if icono %}<i class="bi {{ icono }}" style="color: {{ icon_color }};"></i>{% endif %}
    <span>{{ texto }}</span>
</a>"""
)

_BOTON_CIRCULAR_TPL = _jinja_env.from_string(
    """
<a class="boton rastreo" data-nombre="{{ texto }}" href="{{ url }}" target="_blank" rel="noopener noreferrer" aria-label="{{ texto }}" style="text-decoration: none; display: inline-flex; justify-content: center; align-items: center; width: 65px; height: 65px; border-radius: 50%; {{ extra_style }} color: {{ text_color }}; margin: 10px 8px; cursor: pointer;">
    <i class="bi {{ icono }}" style="color: {{ icon_color }}; font-size: 30px; margin: 0; position: static;"></i>
</a>"""
)

_YOUTUBE_TPL = _jinja_env.from_string(
    """
<div class="video-container" style="margin: 0 auto 15px auto; border-radius: {{ borde_grosor }}px; overflow: hidden; border: {{ borde_grosor }}px solid {{ borde_color }}; width: {{ ancho_video }}%; aspect-ratio: 16/9;">
    <iframe width="100%" height="100%" src="{{ url }}" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen loading="lazy"></iframe>
</div>"""
)

_MAPA_TPL = _jinja_env.from_string(
    """
<div class="mapa-container" style="margin: 0 auto 15px auto; border-radius: {{ borde_grosor }}px; overflow: hidden; border: {{ borde_grosor }}px solid {{ borde_color }}; width: {{ ancho }}%; height: {{ alto }}px;">
    <iframe width="100%" height="100%" src="{{ url }}" style="border:0;" allowfullscreen="" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>
</div>"""
)

_TEXTO_TPL = _jinja_env.from_string(
    """
<div class="texto-bloque" style="margin-bottom: 15px; text-align: {{ alineacion }}; color: {{ text_color }}; font-size: {{ tamano }};">
    {{ contenido }}
</div>"""
)

_SECCION_TPL = _jinja_env.from_string(
    """
<div class="seccion-bloque" style="width: 92%; margin: 20px auto 12px auto; text-align: left; color: {{ text_color }}; font-size: 18px; font-weight: bold; border-bottom: 2px solid {{ borde_color }}; padding-bottom: 6px; box-sizing: border-box;">
    {{ contenido }}
</div>"""
)

_IMAGEN_TPL = _jinja_env.from_string(
    """
<div class="imagen-bloque" style="margin-bottom: 15px; text-align: center;">
    <img src="{{ url }}" alt="Imagen extra" loading="lazy" style="max-width: 100%; border-radius: {{ borde_grosor }}px; border: {{ borde_grosor }}px solid {{ borde_color }};">
</div>"""
)

_BOTON_IMG_TEXTO_TPL = _jinja_env.from_string(
    """
<a class="boton-imagen-texto rastreo" data-nombre="{{ texto }}" href="{{ url }}" target="_blank" rel="noopener noreferrer" style="text-decoration: none; {{ extra_style }} color: {{ text_color }};">
    <img src="{{ imagen_url }}" alt="{{ texto }}" class="boton-imagen-texto-img" loading="lazy">
    <div class="boton-imagen-texto-contenido">{{ texto }}</div>
</a>"""
)

_PRODUCTO_TPL = _jinja_env.from_string(
    """
<div class="producto-card" style="width: 92%; margin: 16px auto; border-radius: 20px; overflow: hidden; {{ extra_style }} color: {{ text_color }}; box-shadow: 0 8px 22px rgba(0,0,0,0.14); text-align: left;">
    {% if imagen_url %}<img src="{{ imagen_url }}" alt="{{ texto }}" style="width: 100%; height: 190px; object-fit: cover; display: block;" loading="lazy">{% endif %}
    <div style="padding: 16px;">
        <div style="font-size: 18px; font-weight: 700; margin-bottom: 4px;">{{ texto }}</div>
        {% if precio %}<div style="font-size: 16px; font-weight: 800; opacity: 0.9; margin-bottom: 12px;">{{ precio }}</div>{% endif %}
        <a class="rastreo" data-nombre="Producto: {{ texto }}" href="{{ wa_url }}" target="_blank" rel="noopener noreferrer" style="display: flex; align-items: center; justify-content: center; gap: 8px; padding: 10px 14px; border-radius: 12px; background: #16a34a; color: #ffffff; text-decoration: none; font-weight: 700; font-size: 15px;">
            <i class="bi bi-whatsapp"></i> Consultar por WhatsApp
        </a>
    </div>
</div>"""
)

_CONTACTO_TPL = _jinja_env.from_string(
    """<a class="rastreo" data-nombre="Guardar Contacto" href="contacto.vcf" download><button type="button" style="{{ contacto_style }} color: {{ contacto_color }};">Guardar Contacto</button></a>"""
)


def sanitize_slug(raw_url: str) -> str:
    slug = (raw_url or "").strip().lower().replace(" ", "-")
    return slug


def sanitize_url(raw_url: str, default: str = "#") -> str:
    """Valida y normaliza URLs de usuario evitando esquemas peligrosos."""
    if not raw_url or not isinstance(raw_url, str):
        return default
    url = raw_url.strip()
    if not url or url == "#":
        return default

    lower = url.lower()
    if lower.startswith(("javascript:", "data:", "vbscript:")):
        return default

    parsed = urlparse(url)
    if parsed.scheme in ("http", "https", "mailto", "tel"):
        return url

    if not parsed.scheme and "." in url:
        return f"https://{url.lstrip('/')}"

    return default


def normalize_youtube_url(raw_url: str) -> str:
    url = sanitize_url(raw_url, default="")
    if not url:
        return ""
    if "watch?v=" in url:
        video_id = url.split("watch?v=", 1)[1].split("&", 1)[0]
        return f"https://www.youtube.com/embed/{video_id}"
    if "youtu.be/" in url:
        video_id = url.split("youtu.be/", 1)[1].split("?", 1)[0]
        return f"https://www.youtube.com/embed/{video_id}"
    if "youtube.com/shorts/" in url:
        video_id = url.split("youtube.com/shorts/", 1)[1].split("?", 1)[0]
        return f"https://www.youtube.com/embed/{video_id}"
    return url


def normalize_map_url(raw_url: str) -> str:
    if not raw_url or not isinstance(raw_url, str):
        return ""
    value = raw_url.strip()
    if "<iframe" in value.lower():
        match = re.search(r'src=["\']([^"\']+)["\']', value, re.IGNORECASE)
        if match:
            value = match.group(1)
    return sanitize_url(value, default="")


def _build_button_style(b: dict) -> str:
    bg = b.get("bg_color") or "white"
    if b.get("glassmorphism", False):
        return (
            f"background-color: color-mix(in srgb, {bg} 25%, transparent); "
            "backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); "
            "box-shadow: 0 8px 32px 0 rgba(0,0,0,0.1); "
            "border: 1px solid rgba(255,255,255,0.4);"
        )
    borde_grosor = b.get("borde_grosor") or "0"
    borde_color = b.get("borde_color") or "#000000"
    return f"background-color: {bg}; border: {borde_grosor}px solid {borde_color};"


def _render_blocks(botones: list, slug: str = "") -> Markup:
    bloques_html = []
    for b in botones or []:
        if not isinstance(b, dict):
            continue
        tipo_original = b.get("tipo", "enlace")
        if tipo_original in ("enlace", "normal", "whatsapp", "correo", "agenda", "ResFormulario", "ResValoracion", ""):
            tipo = "enlace"
        else:
            tipo = tipo_original

        fecha_inicio = (b.get("fecha_inicio") or "").strip()
        fecha_fin = (b.get("fecha_fin") or "").strip()

        if tipo == "enlace":
            extra_style = _build_button_style(b)
            url = sanitize_url(b.get("url", "#"))
            if b.get("forma", "rectangular") == "circular":
                bloques_html.append(
                    _BOTON_CIRCULAR_TPL.render(
                        url=url,
                        icono=b.get("icono") or "bi-link-45deg",
                        texto=b.get("texto") or "Red Social",
                        text_color=b.get("text_color") or "#3aabd4",
                        icon_color=b.get("icon_color") or "#3aabd4",
                        extra_style=extra_style,
                    )
                )
            else:
                bloques_html.append(
                    _BOTON_TPL.render(
                        texto=b.get("texto") or "Botón",
                        url=url,
                        icono=b.get("icono") or "",
                        icon_color=b.get("icon_color") or "#3aabd4",
                        text_color=b.get("text_color") or "#3aabd4",
                        extra_style=extra_style,
                        fecha_inicio=fecha_inicio,
                        fecha_fin=fecha_fin,
                    )
                )
        elif tipo == "lead_magnet":
            bloques_html.append(
                _LEAD_MAGNET_TPL.render(
                    texto=b.get("texto") or "Descargar Recurso",
                    url=sanitize_url(b.get("url", "#")),
                    slug=slug,
                    icono=b.get("icono") or "bi-file-earmark-lock2",
                    icon_color=b.get("icon_color") or "#3aabd4",
                    text_color=b.get("text_color") or "#3aabd4",
                    extra_style=_build_button_style(b),
                    fecha_inicio=fecha_inicio,
                    fecha_fin=fecha_fin,
                )
            )
        elif tipo == "youtube":
            bloques_html.append(
                _YOUTUBE_TPL.render(
                    url=normalize_youtube_url(b.get("url", "")),
                    borde_color=b.get("borde_color") or "transparent",
                    borde_grosor=b.get("borde_grosor") or "0",
                    ancho_video=b.get("ancho_video") or "100",
                )
            )
        elif tipo == "mapa":
            bloques_html.append(
                _MAPA_TPL.render(
                    url=normalize_map_url(b.get("url", "")),
                    borde_color=b.get("borde_color") or "transparent",
                    borde_grosor=b.get("borde_grosor") or "0",
                    ancho=b.get("ancho_video") or "100",
                    alto=b.get("alto_mapa") or "300",
                )
            )
        elif tipo == "texto":
            bloques_html.append(
                _TEXTO_TPL.render(
                    contenido=b.get("texto") or "",
                    alineacion=b.get("alineacion") or "center",
                    text_color=b.get("text_color") or "#000000",
                    tamano=b.get("tamano") or "16px",
                )
            )
        elif tipo == "seccion":
            bloques_html.append(
                _SECCION_TPL.render(
                    contenido=b.get("texto") or "",
                    text_color=b.get("text_color") or "#ffffff",
                    borde_color=b.get("borde_color") or "#ffffff",
                )
            )
        elif tipo == "imagen":
            bloques_html.append(
                _IMAGEN_TPL.render(
                    url=sanitize_url(b.get("url", ""), default=""),
                    borde_color=b.get("borde_color") or "transparent",
                    borde_grosor=b.get("borde_grosor") or "0",
                )
            )
        elif tipo == "boton_imagen_texto":
            bloques_html.append(
                _BOTON_IMG_TEXTO_TPL.render(
                    texto=b.get("texto") or "Botón Img + Texto",
                    url=sanitize_url(b.get("url", "#")),
                    imagen_url=sanitize_url(b.get("imagen_url", ""), default=""),
                    text_color=b.get("text_color") or "#000000",
                    extra_style=_build_button_style(b),
                )
            )
        elif tipo == "producto":
            from urllib.parse import quote
            digits = re.sub(r"\D", "", str(b.get("url") or ""))
            nombre_prod = b.get("texto") or "Producto"
            wa_url = f"https://wa.me/{digits}?text={quote(f'Hola, me interesa: {nombre_prod}')}" if digits else "#"
            bloques_html.append(
                _PRODUCTO_TPL.render(
                    texto=nombre_prod,
                    precio=b.get("precio") or "",
                    imagen_url=sanitize_url(b.get("imagen_url", ""), default=""),
                    wa_url=wa_url,
                    text_color=b.get("text_color") or "#0f172a",
                    extra_style=_build_button_style(b),
                )
            )

    return Markup("\n".join(bloques_html))


def generar_vcard(data: dict, destino: str) -> None:
    nombre = str(data.get("nombre") or "Contacto").replace("\r", " ").replace("\n", " ")
    telefono = str(data.get("telefono") or "").replace("\r", " ").replace("\n", " ")
    correo = str(data.get("correo") or "").replace("\r", " ").replace("\n", " ")
    nota = str(data.get("nota") or "").replace("\r", " ").replace("\n", " ")

    vcard = "BEGIN:VCARD\r\nVERSION:3.0\r\n"
    vcard += f"FN:{nombre}\r\n"
    vcard += f"TEL:{telefono}\r\n"
    if correo:
        vcard += f"EMAIL;type=work:{correo.lower()}\r\n"
    if nota:
        vcard += f"NOTE:{nota}\r\n"
    vcard += "END:VCARD\r\n"

    vcf_path = os.path.join(destino, "contacto.vcf")
    with open(vcf_path, "w", encoding="utf-8") as f:
        f.write(vcard)


def _swap_directory_atomic(tmp_dir: str, destino: str) -> None:
    """Reemplaza destino con tmp_dir preservando el flag .suspended si existía."""
    suspended_src = os.path.join(destino, ".suspended")
    if os.path.isfile(suspended_src):
        shutil.copy2(suspended_src, os.path.join(tmp_dir, ".suspended"))

    backup_dir = None
    if os.path.exists(destino):
        backup_dir = f"{destino}.bak_{uuid.uuid4().hex[:8]}"
        os.replace(destino, backup_dir)

    try:
        os.replace(tmp_dir, destino)
    except Exception:
        if backup_dir and os.path.exists(backup_dir) and not os.path.exists(destino):
            os.replace(backup_dir, destino)
        raise
    else:
        if backup_dir and os.path.exists(backup_dir):
            shutil.rmtree(backup_dir, ignore_errors=True)


def generar_pagina(data: dict, plantilla: str | None = None):
    """Genera la página estática del multilink y devuelve (ok: bool, error: str | None)."""
    slug = sanitize_slug(data.get("url", ""))
    if not SLUG_RE.match(slug):
        return False, "Slug inválido (debe tener 2-63 caracteres a-z, 0-9 o guiones)"

    base_real = os.path.realpath(USUARIOS_DIR)
    destino = os.path.realpath(os.path.join(base_real, slug))
    if not destino.startswith(base_real + os.sep):
        return False, "Ruta de destino insegura"

    if plantilla is None:
        plantilla = data.get("plantilla", "plantilla_comercial")
    if plantilla not in PLANTILLAS_VALIDAS:
        logger.warning("Plantilla '%s' no válida; usando 'plantilla_comercial'.", plantilla)
        plantilla = "plantilla_comercial"

    base_path = os.path.join(TEMPLATES_DIR, plantilla)
    if not os.path.exists(base_path):
        logger.warning("La plantilla '%s' no existe. Usando 'plantilla_comercial'.", plantilla)
        plantilla = "plantilla_comercial"
        base_path = os.path.join(TEMPLATES_DIR, plantilla)

    if not os.path.exists(base_path):
        msg = f"No existe la plantilla '{plantilla}' en {base_path}"
        logger.error(msg)
        return False, msg

    tmp_dir = os.path.join(base_real, f".tmp_{slug}_{uuid.uuid4().hex[:8]}")

    try:
        shutil.copytree(base_path, tmp_dir)

        index_path = os.path.join(tmp_dir, "index.html")
        with open(index_path, "r", encoding="utf-8") as file:
            template_source = file.read()

        # Prevenir caché en el CSS
        template_source = template_source.replace(
            'href="styles.css"', f'href="styles.css?v={int(time.time())}"'
        )

        context = dict(data)
        defaults = {
            "titulo": "",
            "subtitulo": "",
            "fondo": "#ffffff",
            "tamano_foto": "120px",
            "borde": "0%",
            "color_titulo": "#000000",
            "tamano_titulo": "24px",
            "mt_titulo": "10px",
            "mb_titulo": "10px",
            "color_subtitulo": "#000000",
            "tamano_subtitulo": "18px",
            "mt_subtitulo": "5px",
            "mb_subtitulo": "10px",
            "color_footer": "#000000",
            "fuente_titulo": "Arial",
            "fuente_subtitulo": "Arial",
            "fuente_general": "Arial",
        }
        for k, v in defaults.items():
            if not context.get(k):
                context[k] = v

        context["titulo_pagina"] = context.get("titulo_pagina") or context.get("titulo") or slug
        context["imagen"] = sanitize_url(context.get("imagen", ""), default="")

        raw_pixel = re.sub(r"\D", "", str(data.get("meta_pixel_id") or ""))
        raw_ga = re.sub(r"[^A-Za-z0-9-]", "", str(data.get("ga_measurement_id") or ""))
        context["meta_pixel_id"] = raw_pixel
        context["ga_measurement_id"] = raw_ga if raw_ga.startswith(("G-", "GT-", "AW-")) else ""
        context["mostrar_compartir"] = bool(data.get("mostrar_compartir", False))

        if context.get("imagen_fondo"):
            bg_img = sanitize_url(context["imagen_fondo"], default="")
            if bg_img:
                context["fondo"] = f"url('{bg_img}') fixed center / cover"

        context["botones"] = _render_blocks(data.get("botones", []), slug=slug)

        if data.get("mostrar_boton_contacto", False):
            contacto_bg = data.get("contacto_bg") or "#3aabd4"
            contacto_color = data.get("contacto_color") or "white"
            contacto_borde_grosor = data.get("contacto_borde_grosor") or "0"
            contacto_borde_color = data.get("contacto_borde_color") or "#000000"

            if data.get("contacto_glassmorphism", False):
                contacto_style = (
                    f"background-color: color-mix(in srgb, {contacto_bg} 25%, transparent); "
                    "backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); "
                    "box-shadow: 0 8px 32px 0 rgba(0,0,0,0.1); "
                    "border: 1px solid rgba(255,255,255,0.4);"
                )
            else:
                contacto_style = f"background-color: {contacto_bg}; border: {contacto_borde_grosor}px solid {contacto_borde_color};"

            context["boton_contacto"] = Markup(
                _CONTACTO_TPL.render(
                    contacto_style=contacto_style,
                    contacto_color=contacto_color,
                )
            )
            generar_vcard(data, tmp_dir)
        else:
            context["boton_contacto"] = Markup("")

        rendered_html = _jinja_env.from_string(template_source).render(**context)

        with open(index_path, "w", encoding="utf-8") as file:
            file.write(rendered_html)

        _swap_directory_atomic(tmp_dir, destino)
        logger.info("Página generada exitosamente en: %s", destino)
        return True, None

    except Exception as e:
        logger.exception("Error generando página para '%s': %s", slug, e)
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return False, str(e)

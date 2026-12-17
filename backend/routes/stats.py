from flask import Blueprint, request, jsonify
from datetime import datetime
from utils.db import get_db_connection

stats_bp = Blueprint('stats', __name__)

@stats_bp.route('/registro-visita', methods=['POST'])
def registro_visita():
    body = request.get_json(silent=True) or {}
    subdominio = body.get("subdominio") or body.get("subdomain") or "desconocido"
    user_agent = body.get("userAgent", "")
    referrer = body.get("referrer", "")
    visitor_id = body.get("visitorId") or body.get("visitor_id") or ""
    fecha = datetime.utcnow().isoformat()
    
    try:
        conn = get_db_connection()
        conn.execute(
            'INSERT INTO visitas (subdominio, fecha, user_agent, referrer, visitor_id) VALUES (?, ?, ?, ?, ?)',
            (subdominio, fecha, user_agent, referrer, visitor_id)
        )
        conn.commit()
        conn.close()
        return jsonify({"status": "ok"}), 201
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500

@stats_bp.route('/registro-click', methods=['POST'])
def registro_click():
    body = request.get_json(silent=True) or {}
    subdominio = body.get("subdominio") or body.get("subdomain") or "desconocido"
    boton = body.get("boton", "desconocido")
    fecha = datetime.utcnow().isoformat()
    
    try:
        conn = get_db_connection()
        conn.execute(
            'INSERT INTO clicks (subdominio, boton, fecha) VALUES (?, ?, ?)',
            (subdominio, boton, fecha)
        )
        conn.commit()
        conn.close()
        return jsonify({"status": "ok"}), 201
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500

@stats_bp.route('/stats/<path:subdominio>', methods=['GET'])
def estadisticas_subdominio(subdominio):
    try:
        conn = get_db_connection()
        
        # Filtro de mes
        mes = request.args.get('mes', '')
        
        # Visitas totales
        query_visitas = 'SELECT COUNT(*) FROM visitas WHERE subdominio = ?'
        params_visitas = [subdominio]
        if mes:
            query_visitas += ' AND fecha LIKE ?'
            params_visitas.append(f'{mes}%')
            
        visitas_totales = conn.execute(query_visitas, params_visitas).fetchone()[0]
        
        # Clicks totales
        query_clicks = 'SELECT COUNT(*) FROM clicks WHERE subdominio = ?'
        params_clicks = [subdominio]
        if mes:
            query_clicks += ' AND fecha LIKE ?'
            params_clicks.append(f'{mes}%')
            
        clicks_totales = conn.execute(query_clicks, params_clicks).fetchone()[0]
        
        # Clicks por botón
        query_group = 'SELECT boton, COUNT(*) as cantidad FROM clicks WHERE subdominio = ?'
        params_group = [subdominio]
        if mes:
            query_group += ' AND fecha LIKE ?'
            params_group.append(f'{mes}%')
        query_group += ' GROUP BY boton'
        
        clicks_por_boton_rows = conn.execute(query_group, params_group).fetchall()
        clicks_por_boton = {row['boton']: row['cantidad'] for row in clicks_por_boton_rows}
        
        # Referrers (Fuentes de Tráfico)
        query_ref = 'SELECT referrer, COUNT(*) as cantidad FROM visitas WHERE subdominio = ?'
        params_ref = [subdominio]
        if mes:
            query_ref += ' AND fecha LIKE ?'
            params_ref.append(f'{mes}%')
        query_ref += ' GROUP BY referrer ORDER BY cantidad DESC'
        
        visitas_por_referrer_rows = conn.execute(query_ref, params_ref).fetchall()
        visitas_por_referrer = { (row['referrer'] if row['referrer'] else 'Directo'): row['cantidad'] for row in visitas_por_referrer_rows }

        # Tendencia diaria (Visitas y Clicks por día)
        query_v_dia = 'SELECT substr(fecha, 1, 10) as dia, COUNT(*) as cantidad FROM visitas WHERE subdominio = ?'
        params_v_dia = [subdominio]
        if mes:
            query_v_dia += ' AND fecha LIKE ?'
            params_v_dia.append(f'{mes}%')
        query_v_dia += ' GROUP BY dia ORDER BY dia ASC'
        visitas_por_dia = {row['dia']: row['cantidad'] for row in conn.execute(query_v_dia, params_v_dia).fetchall() if row['dia']}

        query_c_dia = 'SELECT substr(fecha, 1, 10) as dia, COUNT(*) as cantidad FROM clicks WHERE subdominio = ?'
        params_c_dia = [subdominio]
        if mes:
            query_c_dia += ' AND fecha LIKE ?'
            params_c_dia.append(f'{mes}%')
        query_c_dia += ' GROUP BY dia ORDER BY dia ASC'
        clicks_por_dia = {row['dia']: row['cantidad'] for row in conn.execute(query_c_dia, params_c_dia).fetchall() if row['dia']}

        # Dispositivos (Móvil vs Escritorio), SO y Navegadores desde user_agent
        query_ua = 'SELECT user_agent FROM visitas WHERE subdominio = ?'
        params_ua = [subdominio]
        if mes:
            query_ua += ' AND fecha LIKE ?'
            params_ua.append(f'{mes}%')
        dispositivos = {"Móvil": 0, "Escritorio": 0}
        sistemas_operativos = {}
        navegadores = {}
        for row in conn.execute(query_ua, params_ua).fetchall():
            ua = (row['user_agent'] or '').lower()
            if any(k in ua for k in ('mobile', 'android', 'iphone', 'ipad', 'ipod')):
                dispositivos["Móvil"] += 1
            else:
                dispositivos["Escritorio"] += 1

            if 'iphone' in ua or 'ipad' in ua or 'ipod' in ua:
                os_name = "iOS"
            elif 'android' in ua:
                os_name = "Android"
            elif 'windows' in ua:
                os_name = "Windows"
            elif 'mac os' in ua or 'macintosh' in ua:
                os_name = "macOS"
            else:
                os_name = "Otro"
            sistemas_operativos[os_name] = sistemas_operativos.get(os_name, 0) + 1

            if 'instagram' in ua:
                nav_name = "Instagram"
            elif 'tiktok' in ua or 'musical_ly' in ua or 'bytedance' in ua:
                nav_name = "TikTok"
            elif 'fban' in ua or 'fbav' in ua or 'facebook' in ua:
                nav_name = "Facebook"
            elif 'edg' in ua:
                nav_name = "Edge"
            elif 'chrome' in ua and 'chromium' not in ua:
                nav_name = "Chrome"
            elif 'safari' in ua:
                nav_name = "Safari"
            else:
                nav_name = "Otro"
            navegadores[nav_name] = navegadores.get(nav_name, 0) + 1

        # Horas pico (00-23)
        query_hora = 'SELECT substr(fecha, 12, 2) as hora, COUNT(*) as cantidad FROM visitas WHERE subdominio = ?'
        params_hora = [subdominio]
        if mes:
            query_hora += ' AND fecha LIKE ?'
            params_hora.append(f'{mes}%')
        query_hora += ' GROUP BY hora ORDER BY hora ASC'
        visitas_por_hora = {
            row['hora']: row['cantidad']
            for row in conn.execute(query_hora, params_hora).fetchall()
            if row['hora'] and row['hora'].isdigit()
        }

        # Visitantes únicos (por visitor_id cuando existe)
        query_uniq = "SELECT COUNT(DISTINCT visitor_id) FROM visitas WHERE subdominio = ? AND visitor_id IS NOT NULL AND visitor_id != ''"
        params_uniq = [subdominio]
        if mes:
            query_uniq += ' AND fecha LIKE ?'
            params_uniq.append(f'{mes}%')
        visitantes_unicos = conn.execute(query_uniq, params_uniq).fetchone()[0]
        
        # Últimos registros
        query_uv = 'SELECT * FROM visitas WHERE subdominio = ?'
        params_uv = [subdominio]
        if mes:
            query_uv += ' AND fecha LIKE ?'
            params_uv.append(f'{mes}%')
        query_uv += ' ORDER BY id DESC LIMIT 10'
        ultimas_visitas = [dict(row) for row in conn.execute(query_uv, params_uv).fetchall()]
        
        query_uc = 'SELECT * FROM clicks WHERE subdominio = ?'
        params_uc = [subdominio]
        if mes:
            query_uc += ' AND fecha LIKE ?'
            params_uc.append(f'{mes}%')
        query_uc += ' ORDER BY id DESC LIMIT 10'
        ultimos_clicks = [dict(row) for row in conn.execute(query_uc, params_uc).fetchall()]
        
        conn.close()
        
        return jsonify({
            "subdominio": subdominio,
            "visitas_totales": visitas_totales,
            "visitantes_unicos": visitantes_unicos,
            "clicks_totales": clicks_totales,
            "clicks_por_boton": clicks_por_boton,
            "visitas_por_referrer": visitas_por_referrer,
            "visitas_por_dia": visitas_por_dia,
            "clicks_por_dia": clicks_por_dia,
            "visitas_por_hora": visitas_por_hora,
            "dispositivos": dispositivos,
            "sistemas_operativos": sistemas_operativos,
            "navegadores": navegadores,
            "ultimas_visitas": ultimas_visitas,
            "ultimos_clicks": ultimos_clicks
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

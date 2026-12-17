"""Publicación en Instagram (cuenta profesional) vía API oficial de Meta.

Lee las credenciales de variables de entorno en Render:
- INSTAGRAM_USER_ID: ID numérico de la cuenta profesional de Instagram.
- INSTAGRAM_ACCESS_TOKEN: token de acceso con permiso de publicación.
- IG_GRAPH_VERSION: opcional, versión de la Graph API.

Si faltan credenciales, publicar_en_instagram devuelve un error claro
sin romper el resto del bot.
"""

import json
import os
import time
import urllib.parse
import urllib.request

INSTAGRAM_USER_ID = os.getenv("INSTAGRAM_USER_ID") or os.getenv("IG_USER_ID")
INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN")
IG_GRAPH_VERSION = os.getenv("IG_GRAPH_VERSION", "v21.0")


def _graph(metodo, ruta, datos):
    datos = dict(datos)
    datos["access_token"] = INSTAGRAM_ACCESS_TOKEN
    url = f"https://graph.facebook.com/{IG_GRAPH_VERSION}/{ruta}"
    if metodo == "GET":
        separador = "&" if "?" in url else "?"
        url += separador + urllib.parse.urlencode(datos)
        peticion = urllib.request.Request(url, method=metodo)
    else:
        peticion = urllib.request.Request(
            url,
            data=urllib.parse.urlencode(datos).encode("utf-8"),
            method=metodo,
        )
    try:
        with urllib.request.urlopen(peticion, timeout=60) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Instagram API {e.code}: {cuerpo}") from e


def publicar_en_instagram(media_url, caption, media_type="IMAGE"):
    """Publica una imagen o un Reel desde una URL pública directa.

    Devuelve {"ok": True, "id": ...} o {"ok": False, "error": ...}.
    """
    if not INSTAGRAM_USER_ID or not INSTAGRAM_ACCESS_TOKEN:
        return {
            "ok": False,
            "error": "Faltan INSTAGRAM_USER_ID o INSTAGRAM_ACCESS_TOKEN en Render.",
        }

    media_type = (media_type or "IMAGE").upper()
    datos = {"caption": caption or ""}
    if media_type in ("VIDEO", "REELS"):
        datos["media_type"] = "REELS"
        datos["video_url"] = media_url
    else:
        datos["image_url"] = media_url

    try:
        contenedor = _graph("POST", f"{INSTAGRAM_USER_ID}/media", datos)
        contenedor_id = contenedor.get("id")
        if not contenedor_id:
            return {"ok": False, "error": f"Sin contenedor: {contenedor}"}

        # Los vídeos tardan en procesarse: esperar a que estén listos.
        for _ in range(30):
            estado = _graph(
                "GET",
                f"{contenedor_id}?fields=status_code",
                {},
            )
            codigo = estado.get("status_code")
            if codigo == "FINISHED":
                break
            if codigo == "ERROR":
                return {"ok": False, "error": f"Procesado falló: {estado}"}
            time.sleep(5)

        publicado = _graph(
            "POST",
            f"{INSTAGRAM_USER_ID}/media_publish",
            {"creation_id": contenedor_id},
        )
        return {"ok": True, "id": publicado.get("id")}
    except Exception as e:
        return {"ok": False, "error": str(e)}

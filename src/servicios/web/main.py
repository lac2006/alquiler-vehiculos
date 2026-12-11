"""
Microservicio WEB: sirve la página web (carpeta ``frontend/``) en su propio
puerto, separada de la API  (FastAPI).

    http://localhost:8080   -> página web (HTML + CSS + JavaScript)
    http://localhost:8000   -> API (gateway)

La página es una aplicación de una sola página: el navegador descarga los
ficheros estáticos y después habla directamente con la API mediante fetch()
(como el frontend de la práctica 2). Este servicio solo:
  * entrega los ficheros de frontend/,
  * genera /config.js con la dirección pública de la API (PUBLIC_API_URL),
  * añade una política de seguridad de contenidos (CSP) a las respuestas.

Arranque individual:  uvicorn servicios.web.main:crear_app --factory --port 8080
"""
import json
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from comun.app_base import crear_app_base
from comun.config import Config

# src/servicios/web/main.py -> raíz del proyecto -> frontend/
CARPETA_POR_DEFECTO = Path(__file__).resolve().parents[3] / "frontend"

# Content-Security-Policy: solo se ejecuta código propio (nada de scripts
# inyectados ni de otros dominios) y solo se puede llamar por fetch a APIs http(s).
_CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self' http: https:; frame-ancestors 'none'; base-uri 'self'; "
        "form-action 'self'")


def crear_app(config: Config | None = None, carpeta: str | Path | None = None) -> FastAPI:
    app = crear_app_base("web", config, titulo="Página web", con_docs=False)
    cfg: Config = app.state.config
    carpeta = Path(carpeta or os.environ.get("WEB_DIR") or CARPETA_POR_DEFECTO)
    if not (carpeta / "index.html").is_file():
        raise RuntimeError(f"No se encuentra la web en {carpeta} (falta index.html).")

    @app.middleware("http")
    async def politica_seguridad(request: Request, call_next):
        respuesta = await call_next(request)
        respuesta.headers["Content-Security-Policy"] = _CSP
        return respuesta

    @app.get("/config.js", include_in_schema=False)
    def configuracion():
        """Le dice a la web dónde está la API. Vacío = mismo ordenador, puerto 8000."""
        contenido = f"window.API_URL = {json.dumps(cfg.url_api_publica)};\n"
        return Response(contenido, media_type="application/javascript")

    # Debe ir lo último: todo lo demás son ficheros de frontend/ (index.html en «/»)
    app.mount("/", StaticFiles(directory=carpeta, html=True), name="web")
    return app

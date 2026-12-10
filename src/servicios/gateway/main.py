"""
API GATEWAY — punto de entrada único al sistema  (FastAPI, puerto 8000: el
único que se publica hacia fuera en docker-compose).

Patrón «API Gateway» de microservicios:
  * El usuario solo conoce una dirección (http://localhost:8000).
  * El gateway reenvía cada petición al microservicio que corresponde
    según el prefijo de la ruta:
        /auth/...        -> auth
        /clientes/...    -> clientes
        /vehiculos/...   -> flota
        /sucursales/...  -> flota
        /alquileres/...  -> alquileres
  * Bloquea las rutas internas (/internal/...) y no expone la pasarela.
  * NO valida el JWT: lo valida cada microservicio (defensa en profundidad:
    aunque alguien llegara a un servicio saltándose el gateway, seguiría
    necesitando un token válido).
  * Activa CORS (como en la práctica 2) para que un frontend web pueda usar la API.
  * Sirve la documentación Swagger de TODA la API en /docs, juntando la
    especificación OpenAPI que genera FastAPI en cada microservicio.

Arranque individual:  uvicorn servicios.gateway.main:crear_app --factory --port 8000
"""
import requests
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from comun.app_base import crear_app_base
from comun.config import Config
from comun.errores import ApiError, ServicioNoDisponibleError

# Cabeceras que el gateway reenvía a los servicios (lista blanca)
_CABECERAS_REENVIO = {"authorization", "content-type", "accept"}

_DESCRIPCION = """
**Arquitectura del Software · Equipo 07**

Microservicios (auth, clientes, flota, alquileres y pasarela de pago) detrás de un API Gateway.

### Cómo probarla
1. Abre **1. Autenticación → POST /auth/login → Try it out → Execute**.
2. Copia el `accessToken` de la respuesta.
3. Pulsa **Authorize** 🔒 (arriba a la derecha), pégalo y acepta.
4. Ya puedes ejecutar cualquier operación con **Try it out**.

Usuarios: `admin@empresa.com` / `Admin1234` · `empleado@empresa.com` / `Empleado123`
"""


def crear_app(config: Config | None = None) -> FastAPI:
    app = crear_app_base("gateway", config, titulo="API · Alquiler de vehículos de empresa",
                         descripcion=_DESCRIPCION, con_docs=False)
    cfg: Config = app.state.config
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                       allow_headers=["*"])

    rutas = {
        "auth": cfg.url_auth,
        "clientes": cfg.url_clientes,
        "vehiculos": cfg.url_flota,
        "sucursales": cfg.url_flota,
        "alquileres": cfg.url_alquileres,
    }
    documentados = {"auth": cfg.url_auth, "clientes": cfg.url_clientes,
                    "flota": cfg.url_flota, "alquileres": cfg.url_alquileres}

    # ------------------------------------------------------- documentación
    def openapi_combinado() -> dict:
        """Junta en una sola especificación la de cada microservicio."""
        spec = {"openapi": "3.1.0",
                "info": {"title": app.title, "version": app.version, "description": _DESCRIPCION},
                "tags": [], "paths": {},
                "components": {"schemas": {}, "securitySchemes": {}}}
        caidos = []
        for nombre, url in documentados.items():
            try:
                sub = requests.get(f"{url}/openapi.json", timeout=3).json()
            except (requests.RequestException, ValueError):
                caidos.append(nombre)
                continue
            spec["openapi"] = sub.get("openapi", spec["openapi"])
            for etiqueta in sub.get("tags", []):
                if etiqueta not in spec["tags"]:
                    spec["tags"].append(etiqueta)
            for ruta, operaciones in sub.get("paths", {}).items():
                if not ruta.startswith("/internal"):
                    spec["paths"][ruta] = operaciones
            for clave in ("schemas", "securitySchemes"):
                spec["components"][clave].update(sub.get("components", {}).get(clave, {}))
        spec["tags"].sort(key=lambda t: t["name"])
        if caidos:
            spec["info"]["description"] += (
                f"\n\n⚠️ **Servicios sin respuesta:** {', '.join(caidos)}")
        return spec

    @app.get("/openapi.json", include_in_schema=False)
    def openapi():
        return JSONResponse(openapi_combinado())

    @app.get("/docs", include_in_schema=False)
    def docs():
        return get_swagger_ui_html(
            openapi_url="/openapi.json", title="API · Alquiler de vehículos",
            swagger_ui_parameters={"persistAuthorization": True, "docExpansion": "list",
                                   "defaultModelsExpandDepth": 0,
                                   "displayRequestDuration": True})

    @app.get("/", include_in_schema=False)
    def inicio(request: Request):
        # Desde un navegador -> directamente a la documentación interactiva
        if "text/html" in request.headers.get("accept", ""):
            return RedirectResponse("/docs")
        return {"aplicacion": "Sistema de gestión de alquiler de vehículos de empresa",
                "equipo": "Equipo 07 — Arquitectura del Software",
                "documentacion": "/docs",
                "recursos": ["/auth/login", "/clientes", "/vehiculos", "/sucursales",
                             "/alquileres"]}

    @app.get("/health/servicios", include_in_schema=False)
    def salud_servicios():
        """Estado de cada microservicio (útil para la presentación)."""
        estado = {}
        for nombre, url in {**documentados, "pasarela_pago": cfg.url_pasarela}.items():
            try:
                ok = requests.get(f"{url}/health", timeout=2).ok
            except requests.RequestException:
                ok = False
            estado[nombre] = "ok" if ok else "caido"
        codigo = 200 if all(v == "ok" for v in estado.values()) else 503
        return JSONResponse(estado, status_code=codigo)

    # --------------------------------------------------- reenvío (proxy)
    @app.api_route("/{ruta:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
                   include_in_schema=False)
    async def proxy(ruta: str, request: Request):
        destino = rutas.get(ruta.split("/", 1)[0])
        if destino is None:  # incluye /internal/... -> nunca se expone
            raise ApiError(404, "Recurso no encontrado.", "NoEncontrado")

        cuerpo = await request.body()
        cabeceras = {k: v for k, v in request.headers.items()
                     if k.lower() in _CABECERAS_REENVIO}
        try:
            # requests es síncrono: se ejecuta en un hilo para no bloquear el servidor
            resp = await run_in_threadpool(
                requests.request, request.method, f"{destino}/{ruta}",
                params=list(request.query_params.multi_items()), data=cuerpo,
                headers=cabeceras, timeout=cfg.timeout_http * 3)
        except requests.RequestException:
            raise ServicioNoDisponibleError(
                f"El servicio que atiende '/{ruta.split('/', 1)[0]}' no está disponible."
            ) from None

        return Response(content=resp.content, status_code=resp.status_code,
                        media_type=resp.headers.get("content-type"))

    return app

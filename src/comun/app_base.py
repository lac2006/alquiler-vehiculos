"""
Fábrica de aplicaciones FastAPI común a todos los microservicios.

Cada servicio llama a ``crear_app_base(...)`` y obtiene una app ya
configurada con: manejo de errores, verificador JWT, endpoint /health,
cabeceras de seguridad y documentación Swagger en /docs.

También define las clases base de los esquemas Pydantic (entrada y salida).
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from .config import Config
from .errores import registrar_manejadores
from .seguridad import GestorJWT

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(name)s] %(levelname)s %(message)s")


class Esquema(BaseModel):
    """Base de los esquemas de ENTRADA (cuerpo JSON de las peticiones).

    * Los campos se escriben en snake_case en Python y en camelCase en JSON
      (``carnet_conducir`` <-> ``carnetConducir``).
    * ``extra="forbid"``: se rechaza cualquier campo no previsto (422). Evita
      ataques de «asignación masiva» (p. ej. colar ``"rol": "ADMINISTRADOR"``).
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True,
                              extra="forbid", str_strip_whitespace=True)


class Salida(BaseModel):
    """Base de los esquemas de SALIDA (``response_model`` de los endpoints).

    Filtran la respuesta: solo salen los campos declarados (así nunca se
    puede escapar, por ejemplo, el hash de una contraseña).
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True,
                              extra="ignore")


def crear_app_base(nombre: str, config: Config | None = None, *, titulo: str,
                   descripcion: str = "", etiquetas: list[dict] | None = None,
                   con_docs: bool = True) -> FastAPI:
    config = config or Config.desde_entorno()
    app = FastAPI(
        title=titulo,
        description=descripcion,
        version="1.0.0",
        openapi_tags=etiquetas,
        docs_url="/docs" if con_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if con_docs else None,
        swagger_ui_parameters={"persistAuthorization": True},
    )
    app.state.nombre = nombre
    app.state.config = config
    app.state.jwt = GestorJWT(config.jwt_secreto, config.jwt_minutos, config.jwt_algoritmo)
    registrar_manejadores(app)

    @app.get("/health", include_in_schema=False)
    def health():
        return {"servicio": nombre, "estado": "ok"}

    @app.middleware("http")
    async def cabeceras_seguridad(request: Request, call_next):
        respuesta = await call_next(request)
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        if not request.url.path.startswith("/docs"):
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    return app

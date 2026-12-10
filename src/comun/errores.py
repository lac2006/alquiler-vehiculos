"""
Tratamiento centralizado de errores (RNF06: códigos HTTP estándar y
mensajes comprensibles).

Igual que en la práctica 2, las excepciones de la lógica de negocio se
traducen a códigos HTTP con ``@app.exception_handler`` y la respuesta usa
el formato habitual de FastAPI, con un campo extra ``codigo``:

    {"detail": "El vehículo 1234BCD no está disponible.", "codigo": "VehiculoNoDisponible"}

Los errores de validación de los esquemas Pydantic los gestiona FastAPI
automáticamente (422 Unprocessable Entity). Nunca se devuelve la traza
interna de Python al cliente (seguridad).
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from models.excepciones import (ConflictoError, CredencialesInvalidasError,
                                DatosInvalidosError, DominioError,
                                PagoRechazadoError, RecursoNoEncontradoError)

log = logging.getLogger(__name__)


class ApiError(Exception):
    """Error con código HTTP explícito, lanzado por la capa API."""

    def __init__(self, estado: int, mensaje: str, codigo: str | None = None):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje
        self.codigo = codigo or type(self).__name__.removesuffix("Error")


class NoAutenticadoError(ApiError):
    def __init__(self, mensaje: str = "Se requiere un token JWT válido."):
        super().__init__(401, mensaje, "NoAutenticado")


class ProhibidoError(ApiError):
    def __init__(self, mensaje: str = "No tienes permisos para esta operación."):
        super().__init__(403, mensaje, "Prohibido")


class DemasiadosIntentosError(ApiError):
    def __init__(self, mensaje: str):
        super().__init__(429, mensaje, "DemasiadosIntentos")


class ServicioNoDisponibleError(ApiError):
    def __init__(self, mensaje: str):
        super().__init__(503, mensaje, "ServicioNoDisponible")


# Traducción excepción de negocio -> código HTTP
# (el orden importa: de la más concreta a la más general).
_MAPA_DOMINIO: list[tuple[type[DominioError], int]] = [
    (DatosInvalidosError, 400),
    (CredencialesInvalidasError, 401),
    (PagoRechazadoError, 402),
    (RecursoNoEncontradoError, 404),
    (ConflictoError, 409),
]


def respuesta_error(estado: int, mensaje: str, codigo: str) -> JSONResponse:
    cabeceras = {"WWW-Authenticate": "Bearer"} if estado == 401 else None
    return JSONResponse(status_code=estado, content={"detail": mensaje, "codigo": codigo},
                        headers=cabeceras)


def registrar_manejadores(app: FastAPI) -> None:
    """Registra en la app los manejadores de errores comunes."""

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, e: ApiError):
        return respuesta_error(e.estado, e.mensaje, e.codigo)

    @app.exception_handler(DominioError)
    async def _dominio_error(request: Request, e: DominioError):
        estado = next((c for clase, c in _MAPA_DOMINIO if isinstance(e, clase)), 400)
        return respuesta_error(estado, e.mensaje, type(e).__name__.removesuffix("Error"))

    @app.exception_handler(Exception)
    async def _inesperado(request: Request, e: Exception):
        log.exception("Error no controlado")
        return respuesta_error(500, "Error interno del servidor.", "ErrorInterno")

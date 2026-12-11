"""
Cliente HTTP para la comunicación síncrona entre microservicios (REST),
con ``requests`` (como el cliente Python de la práctica 2).

Añade:
  * timeout obligatorio (un servicio caído no bloquea al resto),
  * traducción de errores: si el servicio remoto responde 4xx se propaga
    el mismo código y mensaje; si no responde -> 503 Service Unavailable.
"""
from __future__ import annotations

import requests

from .errores import ApiError, ServicioNoDisponibleError


class ClienteServicio:
    def __init__(self, nombre: str, url_base: str, timeout: float = 5.0):
        self._nombre = nombre
        self._url_base = url_base.rstrip("/")
        self._timeout = timeout

    def peticion(self, metodo: str, ruta: str, *, token: str | None = None,
                 json: dict | None = None, params: dict | None = None,
                 cabeceras: dict | None = None) -> dict | list | None:
        headers = dict(cabeceras or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            resp = requests.request(metodo, f"{self._url_base}{ruta}", json=json,
                                    params=params, headers=headers, timeout=self._timeout)
        except requests.RequestException:
            raise ServicioNoDisponibleError(
                f"El servicio de {self._nombre} no está disponible.") from None

        if resp.status_code >= 400:
            try:
                cuerpo = resp.json()
                detalle = cuerpo.get("detail", "Error remoto.")
                if not isinstance(detalle, str):  # 422: lista de errores de validación
                    detalle = f"Datos no válidos para el servicio de {self._nombre}."
                codigo = cuerpo.get("codigo")
            except (ValueError, AttributeError):
                detalle, codigo = f"Error en el servicio de {self._nombre}.", None
            estado = 502 if resp.status_code == 500 else resp.status_code
            raise ApiError(estado, detalle, codigo)
        return resp.json() if resp.content else None

    # Atajos
    def get(self, ruta: str, **kw):
        return self.peticion("GET", ruta, **kw)

    def post(self, ruta: str, **kw):
        return self.peticion("POST", ruta, **kw)

    def put(self, ruta: str, **kw):
        return self.peticion("PUT", ruta, **kw)

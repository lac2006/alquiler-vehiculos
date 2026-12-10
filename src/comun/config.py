"""
Configuración leída de variables de entorno (12-factor app).

Los secretos (clave JWT, claves internas, contraseña del admin inicial)
NUNCA se escriben en el código: se pasan por entorno (fichero .env en
docker-compose). Los valores por defecto solo sirven para desarrollo.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, replace

log = logging.getLogger(__name__)

_SECRETO_DESARROLLO = "solo-para-desarrollo-cambiar-en-produccion-0123456789"


def _bool(valor: str | None, defecto: bool = False) -> bool:
    if valor is None:
        return defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes", "on"}


@dataclass(frozen=True)
class Config:
    # --- Seguridad ---
    jwt_secreto: str = _SECRETO_DESARROLLO
    jwt_algoritmo: str = "HS256"
    jwt_minutos: int = 60
    clave_interna: str = "clave-interna-desarrollo"      # servicio <-> servicio
    clave_pasarela: str = "clave-pasarela-desarrollo"    # API key de la pasarela
    max_intentos_login: int = 5
    bloqueo_login_segundos: int = 60

    # --- Persistencia ---
    data_dir: str | None = None   # None = solo memoria

    # --- Direcciones de los microservicios ---
    url_auth: str = "http://localhost:8001"
    url_clientes: str = "http://localhost:8002"
    url_flota: str = "http://localhost:8003"
    url_alquileres: str = "http://localhost:8004"
    url_pasarela: str = "http://localhost:8005"
    timeout_http: float = 5.0
    # Dirección de la API tal y como la ve el NAVEGADOR (para la página web).
    # Vacío = el mismo ordenador que sirve la web, en el puerto 8000.
    url_api_publica: str = ""

    # --- Datos iniciales ---
    admin_email: str = "admin@empresa.com"
    admin_password: str = "Admin1234"
    empleado_email: str = "empleado@empresa.com"
    empleado_password: str = "Empleado123"
    datos_demo: bool = True

    # --- Pasarela simulada ---
    limite_pasarela: float = 5000.0

    @classmethod
    def desde_entorno(cls, **sobrescribir) -> Config:
        e = os.environ.get
        cfg = cls(
            jwt_secreto=e("JWT_SECRET", _SECRETO_DESARROLLO),
            jwt_minutos=int(e("JWT_EXPIRES_MINUTES", "60")),
            clave_interna=e("INTERNAL_API_KEY", "clave-interna-desarrollo"),
            clave_pasarela=e("PAYMENT_API_KEY", "clave-pasarela-desarrollo"),
            max_intentos_login=int(e("LOGIN_MAX_ATTEMPTS", "5")),
            bloqueo_login_segundos=int(e("LOGIN_LOCK_SECONDS", "60")),
            data_dir=e("DATA_DIR") or None,
            url_auth=e("AUTH_URL", "http://localhost:8001"),
            url_clientes=e("CLIENTES_URL", "http://localhost:8002"),
            url_flota=e("FLOTA_URL", "http://localhost:8003"),
            url_alquileres=e("ALQUILERES_URL", "http://localhost:8004"),
            url_pasarela=e("PASARELA_URL", "http://localhost:8005"),
            timeout_http=float(e("HTTP_TIMEOUT", "5")),
            url_api_publica=e("PUBLIC_API_URL", ""),
            admin_email=e("ADMIN_EMAIL", "admin@empresa.com"),
            admin_password=e("ADMIN_PASSWORD", "Admin1234"),
            empleado_email=e("EMPLEADO_EMAIL", "empleado@empresa.com"),
            empleado_password=e("EMPLEADO_PASSWORD", "Empleado123"),
            datos_demo=_bool(e("SEED_DEMO_DATA"), True),
            limite_pasarela=float(e("PAYMENT_LIMIT", "5000")),
        )
        cfg = replace(cfg, **sobrescribir) if sobrescribir else cfg
        if cfg.jwt_secreto == _SECRETO_DESARROLLO:
            log.warning("JWT_SECRET no definido: usando el secreto de DESARROLLO.")
        if len(cfg.jwt_secreto) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 caracteres.")
        return cfg

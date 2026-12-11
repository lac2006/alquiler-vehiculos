"""
Seguridad: tokens JWT y control de acceso por roles (RF01, RF02, RNF01).

Flujo:
  1. El usuario hace POST /auth/login con email y contraseña.
  2. El servicio de autenticación comprueba el hash y firma un JWT (HS256)
     con: sub (id), rol, nombre, email, iat, exp (caducidad) e iss (emisor).
  3. El cliente envía el token en cada petición:
         Authorization: Bearer <token>
     (en Swagger /docs: botón «Authorize»).
  4. Cada microservicio verifica la firma y la caducidad de forma LOCAL
     (no necesita llamar a auth: arquitectura sin estado / stateless) y la
     dependencia ``requiere_rol(...)`` comprueba que el rol esté permitido.

Uso en un endpoint (inyección de dependencias de FastAPI)::

    @app.post("/vehiculos")
    def alta(datos: VehiculoEntrada, usuario: SoloAdmin): ...

Las llamadas internas entre servicios que no van en nombre de un usuario
(auth -> clientes para validar credenciales) usan una clave interna
compartida en la cabecera ``X-Internal-Key``.
"""
from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from models.enums import Rol

from .errores import NoAutenticadoError, ProhibidoError

EMISOR = "alquiler-vehiculos/auth"


@dataclass(frozen=True)
class UsuarioToken:
    """Datos del usuario extraídos de un token ya verificado."""

    id: int
    rol: Rol
    nombre: str
    email: str
    token: str  # se reenvía a otros servicios cuando hace falta

    @property
    def es_personal(self) -> bool:
        """True si es empleado o administrador."""
        return self.rol in (Rol.EMPLEADO, Rol.ADMINISTRADOR)


class GestorJWT:
    """Crea y verifica tokens JWT firmados con HMAC-SHA256."""

    def __init__(self, secreto: str, minutos: int = 60, algoritmo: str = "HS256"):
        self._secreto = secreto
        self._minutos = minutos
        self._algoritmo = algoritmo

    @property
    def segundos_validez(self) -> int:
        return self._minutos * 60

    def crear_token(self, usuario_id: int, rol: Rol, nombre: str, email: str) -> str:
        ahora = datetime.now(timezone.utc)
        payload = {
            "sub": str(usuario_id),
            "rol": Rol(rol).value,
            "nombre": nombre,
            "email": email,
            "iss": EMISOR,
            "iat": ahora,
            "exp": ahora + timedelta(minutes=self._minutos),
        }
        return jwt.encode(payload, self._secreto, algorithm=self._algoritmo)

    def verificar(self, token: str) -> UsuarioToken:
        try:
            datos = jwt.decode(token, self._secreto, algorithms=[self._algoritmo],
                               issuer=EMISOR,
                               options={"require": ["exp", "iat", "sub", "iss"]})
            return UsuarioToken(id=int(datos["sub"]), rol=Rol(datos["rol"]),
                                nombre=datos.get("nombre", ""), email=datos.get("email", ""),
                                token=token)
        except jwt.ExpiredSignatureError:
            raise NoAutenticadoError("El token ha caducado. Inicia sesión de nuevo.") from None
        except (jwt.InvalidTokenError, KeyError, ValueError):
            raise NoAutenticadoError("Token inválido.") from None


# --------------------------------------------------------------------------- #
#  Dependencias de FastAPI                                                     #
# --------------------------------------------------------------------------- #
# HTTPBearer hace que Swagger muestre el botón «Authorize» para pegar el token.
_esquema_bearer = HTTPBearer(
    auto_error=False,
    description="Pega aquí el **accessToken** obtenido en `POST /auth/login`.")


def usuario_actual(request: Request,
                   credenciales: HTTPAuthorizationCredentials | None = Depends(_esquema_bearer),
                   ) -> UsuarioToken:
    """Dependencia: exige un JWT válido y devuelve el usuario del token."""
    if credenciales is None:
        raise NoAutenticadoError("Falta la cabecera 'Authorization: Bearer <token>'.")
    return request.app.state.jwt.verificar(credenciales.credentials)


def requiere_rol(*roles: Rol):
    """Crea una dependencia que exige uno de los ``roles`` (403 si no)."""
    def dependencia(usuario: UsuarioToken = Depends(usuario_actual)) -> UsuarioToken:
        if roles and usuario.rol not in roles:
            raise ProhibidoError(
                f"Operación reservada a: {', '.join(r.value for r in roles)}.")
        return usuario
    return dependencia


# Atajos para anotar los parámetros de los endpoints
Autenticado = Annotated[UsuarioToken, Depends(usuario_actual)]
SoloPersonal = Annotated[UsuarioToken, Depends(requiere_rol(Rol.EMPLEADO, Rol.ADMINISTRADOR))]
SoloAdmin = Annotated[UsuarioToken, Depends(requiere_rol(Rol.ADMINISTRADOR))]


def requiere_clave_interna(request: Request,
                           x_internal_key: str = Header(default="", alias="X-Internal-Key"),
                           ) -> None:
    """Dependencia para endpoints internos (el gateway no los expone)."""
    esperada = request.app.state.config.clave_interna
    # compare_digest evita ataques de temporización (timing attacks)
    if not hmac.compare_digest(x_internal_key.encode(), esperada.encode()):
        raise NoAutenticadoError("Clave interna incorrecta.")

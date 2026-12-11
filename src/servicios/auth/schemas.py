"""Esquemas Pydantic (entrada/salida) del microservicio de autenticación."""
from typing import Any

from pydantic import Field

from comun.app_base import Esquema, Salida
from models import Rol


# ------------------------------------------------------------------ entrada
class LoginEntrada(Esquema):
    email: str = Field(min_length=3, max_length=120, examples=["empleado@empresa.com"])
    password: str = Field(min_length=1, max_length=128, examples=["Empleado123"])


class EmpleadoEntrada(Esquema):
    nombre: str = Field(examples=["Hugo Hernández"])
    email: str = Field(examples=["hugo@empresa.com"])
    password: str = Field(examples=["Hugo12345"])
    numero_empleado: str = Field(examples=["E-002"])
    rol: Rol = Field(default=Rol.EMPLEADO, description="EMPLEADO o ADMINISTRADOR")


# ------------------------------------------------------------------- salida
class TokenSalida(Salida):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int = Field(description="Segundos de validez del token")
    usuario: dict[str, Any]


class UsuarioActualSalida(Salida):
    id: int
    nombre: str
    email: str
    rol: Rol


class EmpleadoSalida(Salida):
    id: int
    nombre: str
    email: str
    rol: Rol
    numero_empleado: str

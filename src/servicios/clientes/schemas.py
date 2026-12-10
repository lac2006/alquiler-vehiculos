"""Esquemas Pydantic (entrada/salida) del microservicio de clientes."""
from pydantic import Field

from comun.app_base import Esquema, Salida
from models import Rol


# ------------------------------------------------------------------ entrada
class ClienteEntrada(Esquema):
    nombre: str = Field(examples=["Teo Losada"])
    email: str = Field(examples=["teo@correo.com"])
    password: str = Field(description="Mínimo 8 caracteres, con letras y números",
                          examples=["Cliente123"])
    dni: str = Field(description="DNI o NIE con letra de control correcta",
                     examples=["12345678Z"])
    telefono: str = Field(examples=["600111222"])
    carnet_conducir: str = Field(examples=["B-998877"])


class ClienteCambios(Esquema):
    """Todos los campos son opcionales: solo se cambia lo que se envía."""

    nombre: str | None = None
    email: str | None = None
    password: str | None = None
    telefono: str | None = Field(default=None, examples=["699999999"])
    carnet_conducir: str | None = None


class CredencialesEntrada(Esquema):
    email: str
    password: str


# ------------------------------------------------------------------- salida
class ClienteSalida(Salida):
    id: int
    nombre: str
    email: str
    rol: Rol
    dni: str
    telefono: str
    carnet_conducir: str

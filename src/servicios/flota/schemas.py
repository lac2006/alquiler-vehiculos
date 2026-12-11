"""Esquemas Pydantic (entrada/salida) del microservicio de flota."""
from pydantic import Field

from comun.app_base import Esquema, Salida
from models import EstadoVehiculo


# ------------------------------------------------------------------ entrada
class VehiculoEntrada(Esquema):
    matricula: str = Field(description="Formato 1234BCD", examples=["4321XYZ"])
    marca: str = Field(examples=["Seat"])
    modelo: str = Field(examples=["León"])
    precio_dia: float = Field(gt=0, examples=[40])
    sucursal_id: int = Field(examples=[1])


class VehiculoCambios(Esquema):
    """Todos los campos son opcionales: solo se cambia lo que se envía."""

    marca: str | None = None
    modelo: str | None = None
    precio_dia: float | None = Field(default=None, gt=0, examples=[42])
    sucursal_id: int | None = None
    estado: EstadoVehiculo | None = Field(
        default=None, description="Solo DISPONIBLE o MANTENIMIENTO", examples=["MANTENIMIENTO"])


class EstadoEntrada(Esquema):
    estado: EstadoVehiculo
    sucursal_id: int | None = Field(
        default=None, description="Opcional: mueve el vehículo a esta sucursal "
                                  "(devolución en otra sucursal)")


class SucursalEntrada(Esquema):
    nombre: str = Field(examples=["Valencia Centro"])
    direccion: str = Field(examples=["Calle Colón 1, Valencia"])


class SucursalCambios(Esquema):
    nombre: str | None = None
    direccion: str | None = None


# ------------------------------------------------------------------- salida
class VehiculoSalida(Salida):
    id: int
    matricula: str
    marca: str
    modelo: str
    precio_dia: float
    estado: EstadoVehiculo
    sucursal_id: int | None = None


class SucursalSalida(Salida):
    id: int
    nombre: str
    direccion: str
    numero_vehiculos: int


class SucursalDetalleSalida(SucursalSalida):
    vehiculos: list[VehiculoSalida]

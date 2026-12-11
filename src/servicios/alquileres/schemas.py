"""Esquemas Pydantic (entrada/salida) del microservicio de alquileres."""
from datetime import date

from pydantic import Field

from comun.app_base import Esquema, Salida
from models import EstadoAlquiler, Extra, MetodoPago


# ------------------------------------------------------------------ entrada
class AlquilerEntrada(Esquema):
    cliente_id: int = Field(examples=[1])
    vehiculo_id: int = Field(examples=[1])
    fecha_inicio: date = Field(description="Hoy o una fecha futura (AAAA-MM-DD)")
    fecha_fin: date = Field(description="Igual o posterior a la de inicio")
    metodo_pago: MetodoPago = MetodoPago.TARJETA
    extras: list[Extra] = Field(
        default_factory=list, examples=[["SEGURO_TODO_RIESGO", "GPS"]],
        description="Extras y seguros, que se cobran por día: SEGURO_TODO_RIESGO (12 €), "
                    "CONDUCTOR_ADICIONAL (6 €), GPS (5 €) y SILLA_INFANTIL (4 €).")


class DevolucionEntrada(Esquema):
    fecha_devolucion: date | None = Field(
        default=None, description="Opcional: por defecto, hoy. Permite simular retrasos.")
    metodo_pago_recargo: MetodoPago = MetodoPago.TARJETA
    deposito_lleno: bool = Field(default=True, description="Si es false se cobran 40 € de combustible")
    cargo_danos: float = Field(default=0, ge=0, le=5000, description="Importe de los daños (0 si no hay)")
    descripcion_danos: str = Field(default="", max_length=200, examples=["Rayón en la puerta trasera"])
    sucursal_devolucion_id: int | None = Field(
        default=None, description="Sucursal donde se devuelve; por defecto, la misma")


# ------------------------------------------------------------------- salida
class PagoSalida(Salida):
    id: int
    importe: float
    metodo: MetodoPago
    concepto: str
    fecha: date
    referencia: str | None = None
    aprobado: bool | None = None


class ExtraSalida(Salida):
    codigo: Extra
    nombre: str
    precio_dia: float
    importe: float


class VehiculoAlquilado(Salida):
    id: int
    matricula: str
    marca: str
    modelo: str
    precio_dia: float


class AlquilerSalida(Salida):
    id: int
    cliente_id: int
    empleado_id: int | None = None
    vehiculo: VehiculoAlquilado
    fecha_inicio: date
    fecha_fin: date
    fecha_devolucion_real: date | None = None
    estado: EstadoAlquiler
    dias: int
    coste_base: float
    extras: list[ExtraSalida] = []
    importe_extras: float = 0
    descuento: float = 0
    importe_alquiler: float = 0
    recargo: float
    cargo_combustible: float = 0
    cargo_danos: float = 0
    descripcion_danos: str = ""
    sucursal_devolucion_id: int | None = None
    coste_total: float
    importe_pagado: float
    pagos: list[PagoSalida]

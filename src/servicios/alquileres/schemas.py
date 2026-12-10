"""Esquemas Pydantic (entrada/salida) del microservicio de alquileres."""
from datetime import date

from pydantic import Field

from comun.app_base import Esquema, Salida
from models import EstadoAlquiler, MetodoPago


# ------------------------------------------------------------------ entrada
class AlquilerEntrada(Esquema):
    cliente_id: int = Field(examples=[1])
    vehiculo_id: int = Field(examples=[1])
    fecha_inicio: date = Field(description="Hoy o una fecha futura (AAAA-MM-DD)")
    fecha_fin: date = Field(description="Igual o posterior a la de inicio")
    metodo_pago: MetodoPago = MetodoPago.TARJETA


class DevolucionEntrada(Esquema):
    fecha_devolucion: date | None = Field(
        default=None, description="Opcional: por defecto, hoy. Permite simular retrasos.")
    metodo_pago_recargo: MetodoPago = MetodoPago.TARJETA


# ------------------------------------------------------------------- salida
class PagoSalida(Salida):
    id: int
    importe: float
    metodo: MetodoPago
    concepto: str
    fecha: date
    referencia: str | None = None
    aprobado: bool | None = None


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
    recargo: float
    coste_total: float
    importe_pagado: float
    pagos: list[PagoSalida]

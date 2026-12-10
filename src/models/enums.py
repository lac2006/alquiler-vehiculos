"""
Enumeraciones del dominio.

Corresponden a las tres <<enumeration>> del diagrama de clases
(EstadoVehiculo, EstadoAlquiler, MetodoPago) más el enumerado Rol,
que usamos para el control de acceso (RF02).

Heredan de ``str`` para que se serialicen directamente a JSON
(``EstadoVehiculo.DISPONIBLE == "DISPONIBLE"``).
"""
from enum import Enum


class EstadoVehiculo(str, Enum):
    """Estados posibles de un vehículo de la flota."""

    DISPONIBLE = "DISPONIBLE"
    ALQUILADO = "ALQUILADO"
    MANTENIMIENTO = "MANTENIMIENTO"


class EstadoAlquiler(str, Enum):
    """Ciclo de vida de un alquiler."""

    ACTIVO = "ACTIVO"
    FINALIZADO = "FINALIZADO"
    CANCELADO = "CANCELADO"


class MetodoPago(str, Enum):
    """Formas de pago aceptadas por la pasarela."""

    TARJETA = "TARJETA"
    EFECTIVO = "EFECTIVO"
    TRANSFERENCIA = "TRANSFERENCIA"


class Rol(str, Enum):
    """Rol del usuario autenticado. Viaja dentro del token JWT."""

    CLIENTE = "CLIENTE"
    EMPLEADO = "EMPLEADO"
    ADMINISTRADOR = "ADMINISTRADOR"

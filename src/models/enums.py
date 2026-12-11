"""
Enumeraciones del dominio.

Corresponden a las tres <<enumeration>> del diagrama de clases
(EstadoVehiculo, EstadoAlquiler, MetodoPago) más el enumerado Rol, que
usamos para el control de acceso (RF02), y Extra (extras y seguros del alquiler).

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


class Extra(str, Enum):
    """Extras y seguros que se pueden añadir a un alquiler (se cobran por día)."""

    SEGURO_TODO_RIESGO = "SEGURO_TODO_RIESGO"
    CONDUCTOR_ADICIONAL = "CONDUCTOR_ADICIONAL"
    GPS = "GPS"
    SILLA_INFANTIL = "SILLA_INFANTIL"


class Rol(str, Enum):
    """Rol del usuario autenticado. Viaja dentro del token JWT."""

    CLIENTE = "CLIENTE"
    EMPLEADO = "EMPLEADO"
    ADMINISTRADOR = "ADMINISTRADOR"

"""
Pasarela de pago (actor secundario externo).

Definimos una *interfaz* abstracta ``PasarelaPago``. El dominio (la clase
Pago) depende solo de esta abstracción y no de una implementación concreta
(principio de Inversión de Dependencias, la «D» de SOLID):

* ``PasarelaSimulada``  -> implementación en memoria (demo por consola y tests).
* ``PasarelaHTTP``      -> implementación que llama al microservicio
                            ``pasarela_pago`` por HTTP (servicios/alquileres).
"""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from .enums import MetodoPago
from .validaciones import euros


@dataclass(frozen=True)
class ResultadoCobro:
    """Respuesta de la pasarela a una petición de cobro."""

    aprobado: bool
    referencia: str | None = None
    motivo: str | None = None


class PasarelaPago(ABC):
    """Interfaz que debe cumplir cualquier pasarela de pago."""

    @abstractmethod
    def cobrar(self, importe: float, metodo: MetodoPago, concepto: str = "") -> ResultadoCobro:
        """Intenta cobrar ``importe`` y devuelve si se ha aprobado."""


class PasarelaSimulada(PasarelaPago):
    """Pasarela falsa: aprueba todo salvo los importes que superan un límite.

    El límite sirve para poder demostrar el caso «pago rechazado».
    """

    def __init__(self, limite: float = 5000.0):
        self._limite = limite
        self.cobros_realizados: list[tuple[float, MetodoPago, str]] = []

    def cobrar(self, importe: float, metodo: MetodoPago, concepto: str = "") -> ResultadoCobro:
        if importe <= 0:
            return ResultadoCobro(False, motivo="Importe no válido.")
        if importe > self._limite:
            return ResultadoCobro(False, motivo=f"Importe superior al límite de {euros(self._limite)}.")
        self.cobros_realizados.append((importe, MetodoPago(metodo), concepto))
        return ResultadoCobro(True, referencia=f"SIM-{uuid.uuid4().hex[:10].upper()}")

"""
Excepciones del dominio.

El dominio no sabe nada de HTTP: solo lanza estas excepciones.
Es la capa API (``comun/errores.py``) la que las traduce a códigos
HTTP (400, 402, 404, 409...). Así se respeta la separación en capas.
"""


class DominioError(Exception):
    """Clase base de todos los errores de negocio."""

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


class DatosInvalidosError(DominioError):
    """Los datos recibidos no cumplen las reglas de validación (-> 400)."""


class RecursoNoEncontradoError(DominioError):
    """El recurso solicitado no existe (-> 404)."""


class ConflictoError(DominioError):
    """La operación choca con el estado actual de los datos (-> 409)."""


class DniDuplicadoError(ConflictoError):
    """Ya existe un cliente con ese DNI (RF03)."""


class EmailDuplicadoError(ConflictoError):
    """Ya existe un usuario con ese email."""


class VehiculoNoDisponibleError(ConflictoError):
    """El vehículo no está DISPONIBLE (RF08 / RNF05)."""


class TransicionEstadoInvalidaError(ConflictoError):
    """Cambio de estado no permitido (p. ej. ALQUILADO -> ALQUILADO)."""


class AlquilerNoActivoError(ConflictoError):
    """Se intenta devolver/cancelar un alquiler que ya no está ACTIVO."""


class PagoRechazadoError(DominioError):
    """La pasarela de pago ha rechazado el cobro (-> 402)."""


class CredencialesInvalidasError(DominioError):
    """Email o contraseña incorrectos (-> 401)."""

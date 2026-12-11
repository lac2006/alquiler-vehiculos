"""
MODELOS (capa de dominio): las clases del diagrama de clases (Entrega 1,
apartado 5.2). Mismo papel que la carpeta ``models/`` de las prácticas 1 y 2.

No depende de FastAPI ni de HTTP: se puede usar desde un script de consola
(main.py de la raíz), desde los tests o desde cualquiera de los microservicios.
"""
from .alquiler import Alquiler, Pago
from .enums import EstadoAlquiler, EstadoVehiculo, Extra, MetodoPago, Rol
from .excepciones import (AlquilerNoActivoError, ConflictoError,
                          CredencialesInvalidasError, DatosInvalidosError,
                          DniDuplicadoError, DominioError, EmailDuplicadoError,
                          PagoRechazadoError, RecursoNoEncontradoError,
                          TransicionEstadoInvalidaError,
                          VehiculoNoDisponibleError)
from .pasarela import PasarelaPago, PasarelaSimulada, ResultadoCobro
from .usuario import Administrador, Cliente, Empleado, Usuario
from .vehiculo import Sucursal, Vehiculo

__all__ = [
    "Usuario", "Cliente", "Empleado", "Administrador",
    "Vehiculo", "Sucursal", "Alquiler", "Pago",
    "EstadoVehiculo", "EstadoAlquiler", "MetodoPago", "Rol", "Extra",
    "PasarelaPago", "PasarelaSimulada", "ResultadoCobro",
    "DominioError", "DatosInvalidosError", "RecursoNoEncontradoError",
    "ConflictoError", "DniDuplicadoError", "EmailDuplicadoError",
    "VehiculoNoDisponibleError", "TransicionEstadoInvalidaError",
    "AlquilerNoActivoError", "PagoRechazadoError", "CredencialesInvalidasError",
]

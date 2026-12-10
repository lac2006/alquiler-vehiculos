"""
Jerarquía de usuarios del sistema (diagrama de clases, parte superior).

    Usuario (abstracta)
      ├── Cliente
      └── Empleado
            └── Administrador

Correspondencia de la visibilidad UML con Python:
  * ``#`` protegido  -> un guion bajo      (``self._nombre``)
  * ``-`` privado    -> dos guiones bajos  (``self.__dni``, name mangling)
  * ``+`` público    -> sin guion          (métodos y propiedades)

Los atributos se exponen en solo-lectura mediante ``@property``
(encapsulación) y se modifican únicamente a través de métodos que validan.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING

from . import contrasena
from .enums import EstadoVehiculo, MetodoPago, Rol
from .excepciones import DatosInvalidosError, VehiculoNoDisponibleError
from .validaciones import (texto_obligatorio, validar_dni, validar_email,
                           validar_password, validar_telefono)

if TYPE_CHECKING:  # solo para las anotaciones de tipo, evita imports circulares
    from .alquiler import Alquiler
    from .pasarela import PasarelaPago
    from .vehiculo import Sucursal, Vehiculo


# --------------------------------------------------------------------------- #
#  Usuario (abstracta)                                                         #
# --------------------------------------------------------------------------- #
class Usuario(ABC):
    """Clase abstracta con los datos comunes a cualquier persona que usa el sistema.

    Nunca se instancia directamente: siempre se crea un Cliente, un Empleado
    o un Administrador. La contraseña NUNCA se guarda en claro (RNF01):
    solo almacenamos su hash.
    """

    def __init__(self, id: int | None, nombre: str, email: str,
                 password: str | None = None, password_hash: str | None = None):
        self._id = id
        self._nombre = texto_obligatorio(nombre, "nombre")
        self._email = validar_email(email)
        if password_hash:
            self._password_hash = password_hash
        elif password is not None:
            self._password_hash = contrasena.cifrar(validar_password(password))
        else:
            raise DatosInvalidosError("Se necesita una contraseña para crear el usuario.")

    # ----- propiedades de solo lectura ------------------------------------
    @property
    def id(self) -> int | None:
        return self._id

    @id.setter
    def id(self, valor: int) -> None:
        """El repositorio asigna el id al guardar el objeto por primera vez."""
        if self._id is not None:
            raise DatosInvalidosError("El id de un usuario no se puede cambiar.")
        self._id = valor

    @property
    def nombre(self) -> str:
        return self._nombre

    @property
    def email(self) -> str:
        return self._email

    @property
    def password_hash(self) -> str:
        return self._password_hash

    @property
    @abstractmethod
    def rol(self) -> Rol:
        """Cada subclase indica su rol (polimorfismo)."""

    # ----- comportamiento ---------------------------------------------------
    def autenticar(self, password: str) -> bool:
        """+autenticar(password): bool  — compara con el hash almacenado."""
        if not isinstance(password, str):
            return False
        return contrasena.verificar(password, self._password_hash)

    def cambiar_password(self, nueva: str) -> None:
        self._password_hash = contrasena.cifrar(validar_password(nueva))

    def actualizar_datos_basicos(self, nombre: str | None = None,
                                 email: str | None = None) -> None:
        if nombre is not None:
            self._nombre = texto_obligatorio(nombre, "nombre")
        if email is not None:
            self._email = validar_email(email)

    def to_dict(self, incluir_hash: bool = False) -> dict:
        """Representación JSON. El hash solo se incluye para persistir."""
        datos = {"id": self._id, "nombre": self._nombre,
                 "email": self._email, "rol": self.rol.value}
        if incluir_hash:
            datos["passwordHash"] = self._password_hash
        return datos

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self._id} email={self._email}>"


# --------------------------------------------------------------------------- #
#  Cliente                                                                     #
# --------------------------------------------------------------------------- #
class Cliente(Usuario):
    """Persona o empresa que alquila vehículos."""

    def __init__(self, id: int | None, nombre: str, email: str, dni: str,
                 telefono: str, carnet_conducir: str,
                 password: str | None = None, password_hash: str | None = None):
        super().__init__(id, nombre, email, password, password_hash)
        self.__dni = validar_dni(dni)
        self.__telefono = validar_telefono(telefono)
        self.__carnet_conducir = texto_obligatorio(carnet_conducir, "carnetConducir", 30)
        # Historial en memoria: lo usa la demo por consola (main.py).
        # En la versión de microservicios el historial lo guarda el
        # servicio de alquileres y se consulta con GET /alquileres?clienteId=
        self.__historial: list[Alquiler] = []

    @property
    def rol(self) -> Rol:
        return Rol.CLIENTE

    @property
    def dni(self) -> str:
        return self.__dni

    @property
    def telefono(self) -> str:
        return self.__telefono

    @property
    def carnet_conducir(self) -> str:
        return self.__carnet_conducir

    def actualizar(self, nombre: str | None = None, email: str | None = None,
                   telefono: str | None = None, carnet_conducir: str | None = None) -> None:
        """RF04: modificar datos del cliente. El DNI no se puede cambiar."""
        self.actualizar_datos_basicos(nombre, email)
        if telefono is not None:
            self.__telefono = validar_telefono(telefono)
        if carnet_conducir is not None:
            self.__carnet_conducir = texto_obligatorio(carnet_conducir, "carnetConducir", 30)

    def agregar_al_historial(self, alquiler: Alquiler) -> None:
        self.__historial.append(alquiler)

    def consultar_historial(self) -> list[Alquiler]:
        """+consultarHistorial(): List[Alquiler]  (RF12)."""
        return list(self.__historial)  # copia: nadie modifica la lista desde fuera

    def to_dict(self, incluir_hash: bool = False) -> dict:
        datos = super().to_dict(incluir_hash)
        datos.update({"dni": self.__dni, "telefono": self.__telefono,
                      "carnetConducir": self.__carnet_conducir})
        return datos

    @classmethod
    def from_dict(cls, d: dict) -> Cliente:
        return cls(id=d.get("id"), nombre=d["nombre"], email=d["email"], dni=d["dni"],
                   telefono=d["telefono"], carnet_conducir=d["carnetConducir"],
                   password=d.get("password"), password_hash=d.get("passwordHash"))


# --------------------------------------------------------------------------- #
#  Empleado                                                                    #
# --------------------------------------------------------------------------- #
class Empleado(Usuario):
    """Trabajador de la empresa: registra clientes, alquileres y devoluciones."""

    def __init__(self, id: int | None, nombre: str, email: str, numero_empleado: str,
                 password: str | None = None, password_hash: str | None = None):
        super().__init__(id, nombre, email, password, password_hash)
        self.__numero_empleado = texto_obligatorio(numero_empleado, "numeroEmpleado", 20)

    @property
    def rol(self) -> Rol:
        return Rol.EMPLEADO

    @property
    def numero_empleado(self) -> str:
        return self.__numero_empleado

    def registrar_alquiler(self, cliente: Cliente, vehiculo: Vehiculo,
                           fecha_inicio: date, fecha_fin: date,
                           metodo_pago: MetodoPago, pasarela: PasarelaPago,
                           id: int | None = None) -> Alquiler:
        """+registrarAlquiler(): Alquiler

        Sigue el diagrama de secuencia «Alquilar vehículo»:
        estaDisponible() -> crear Alquiler -> calcularCoste() ->
        añadirPago() -> cambiarEstado(ALQUILADO).
        """
        from .alquiler import Alquiler  # import local para evitar ciclo

        if not vehiculo.esta_disponible():
            raise VehiculoNoDisponibleError(
                f"El vehículo {vehiculo.matricula} no está disponible.")
        alquiler = Alquiler(id=id, cliente_id=cliente.id, vehiculo=vehiculo,
                            fecha_inicio=fecha_inicio, fecha_fin=fecha_fin,
                            empleado_id=self.id)
        alquiler.calcular_coste()
        alquiler.anadir_pago(alquiler.coste_total, metodo_pago, pasarela)
        vehiculo.cambiar_estado(EstadoVehiculo.ALQUILADO)
        cliente.agregar_al_historial(alquiler)
        return alquiler

    def registrar_devolucion(self, alquiler: Alquiler, vehiculo: Vehiculo,
                             fecha_real: date, pasarela: PasarelaPago,
                             metodo_recargo: MetodoPago = MetodoPago.TARJETA) -> Alquiler:
        """+registrarDevolucion(): Alquiler

        Sigue el diagrama de secuencia «Devolver vehículo»:
        finalizar(fechaReal) [calcula y cobra recargo] -> cambiarEstado(DISPONIBLE).
        """
        if vehiculo.id != alquiler.vehiculo_id:
            raise DatosInvalidosError("El vehículo no corresponde a este alquiler.")
        alquiler.finalizar(fecha_real, pasarela, metodo_recargo)
        vehiculo.cambiar_estado(EstadoVehiculo.DISPONIBLE)
        return alquiler

    def to_dict(self, incluir_hash: bool = False) -> dict:
        datos = super().to_dict(incluir_hash)
        datos["numeroEmpleado"] = self.__numero_empleado
        return datos

    @classmethod
    def from_dict(cls, d: dict) -> Empleado:
        """Crea un Empleado o un Administrador según el campo 'rol'."""
        clase = Administrador if d.get("rol") == Rol.ADMINISTRADOR.value else Empleado
        return clase(id=d.get("id"), nombre=d["nombre"], email=d["email"],
                     numero_empleado=d["numeroEmpleado"], password=d.get("password"),
                     password_hash=d.get("passwordHash"))


# --------------------------------------------------------------------------- #
#  Administrador                                                               #
# --------------------------------------------------------------------------- #
class Administrador(Empleado):
    """Empleado con permisos adicionales para gestionar la flota.

    Hereda todo lo que hace un Empleado (generalización «es un»).
    """

    ACCIONES_FLOTA = ("alta", "baja", "mantenimiento", "reactivar")

    @property
    def rol(self) -> Rol:
        return Rol.ADMINISTRADOR

    def gestionar_flota(self, sucursal: Sucursal, vehiculo: Vehiculo,
                        accion: str = "alta") -> None:
        """+gestionarFlota(): void

        * alta          -> añade el vehículo a la sucursal
        * baja          -> lo retira (no se puede si está alquilado)
        * mantenimiento -> lo pasa a MANTENIMIENTO
        * reactivar     -> lo devuelve a DISPONIBLE tras el mantenimiento
        """
        if accion == "alta":
            sucursal.anadir_vehiculo(vehiculo)
        elif accion == "baja":
            sucursal.quitar_vehiculo(vehiculo)
        elif accion == "mantenimiento":
            vehiculo.cambiar_estado(EstadoVehiculo.MANTENIMIENTO)
        elif accion == "reactivar":
            vehiculo.cambiar_estado(EstadoVehiculo.DISPONIBLE)
        else:
            raise DatosInvalidosError(
                f"Acción '{accion}' no válida. Usa una de: {', '.join(self.ACCIONES_FLOTA)}.")

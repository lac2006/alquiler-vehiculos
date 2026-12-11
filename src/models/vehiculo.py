"""
Flota: Vehiculo y Sucursal.

Relación del diagrama: Sucursal ◇—— Vehiculo  (agregación 1 — 0..*)
La sucursal *agrupa* vehículos, pero un vehículo existe aunque la
sucursal desaparezca o se traslade a otra (por eso es agregación y no
composición).
"""
from __future__ import annotations

from .enums import EstadoVehiculo
from .excepciones import (DatosInvalidosError, TransicionEstadoInvalidaError,
                          VehiculoNoDisponibleError)
from .validaciones import texto_obligatorio, validar_matricula, validar_precio


class Vehiculo:
    """Vehículo de la flota de la empresa."""

    # Máquina de estados: desde cada estado, a qué estados se puede pasar.
    TRANSICIONES = {
        EstadoVehiculo.DISPONIBLE: {EstadoVehiculo.ALQUILADO, EstadoVehiculo.MANTENIMIENTO},
        EstadoVehiculo.ALQUILADO: {EstadoVehiculo.DISPONIBLE},
        EstadoVehiculo.MANTENIMIENTO: {EstadoVehiculo.DISPONIBLE},
    }

    def __init__(self, id: int | None, matricula: str, marca: str, modelo: str,
                 precio_dia: float, estado: EstadoVehiculo = EstadoVehiculo.DISPONIBLE,
                 sucursal_id: int | None = None):
        self.__id = id
        self.__matricula = validar_matricula(matricula)
        self.__marca = texto_obligatorio(marca, "marca", 50)
        self.__modelo = texto_obligatorio(modelo, "modelo", 50)
        self.__precio_dia = validar_precio(precio_dia)
        self.__estado = EstadoVehiculo(estado)
        self.__sucursal_id = sucursal_id

    # ----- propiedades -----------------------------------------------------
    @property
    def id(self) -> int | None:
        return self.__id

    @id.setter
    def id(self, valor: int) -> None:
        if self.__id is not None:
            raise DatosInvalidosError("El id de un vehículo no se puede cambiar.")
        self.__id = valor

    @property
    def matricula(self) -> str:
        return self.__matricula

    @property
    def marca(self) -> str:
        return self.__marca

    @property
    def modelo(self) -> str:
        return self.__modelo

    @property
    def precio_dia(self) -> float:
        return self.__precio_dia

    @property
    def estado(self) -> EstadoVehiculo:
        return self.__estado

    @property
    def sucursal_id(self) -> int | None:
        return self.__sucursal_id

    # ----- comportamiento ---------------------------------------------------
    def esta_disponible(self) -> bool:
        """+estaDisponible(): bool"""
        return self.__estado == EstadoVehiculo.DISPONIBLE

    def cambiar_estado(self, nuevo: EstadoVehiculo) -> None:
        """+cambiarEstado(estado): void — valida la transición.

        Es la pieza que garantiza RNF05: un vehículo ALQUILADO no puede
        volver a alquilarse hasta que se devuelva.
        """
        nuevo = EstadoVehiculo(nuevo)
        if nuevo == EstadoVehiculo.ALQUILADO and not self.esta_disponible():
            raise VehiculoNoDisponibleError(
                f"El vehículo {self.__matricula} no está disponible "
                f"(estado actual: {self.__estado.value}).")
        if nuevo not in self.TRANSICIONES[self.__estado]:
            raise TransicionEstadoInvalidaError(
                f"No se puede pasar de {self.__estado.value} a {nuevo.value}.")
        self.__estado = nuevo

    def actualizar(self, marca: str | None = None, modelo: str | None = None,
                   precio_dia: float | None = None) -> None:
        """RF05: modificar datos del vehículo (la matrícula es inmutable)."""
        if marca is not None:
            self.__marca = texto_obligatorio(marca, "marca", 50)
        if modelo is not None:
            self.__modelo = texto_obligatorio(modelo, "modelo", 50)
        if precio_dia is not None:
            self.__precio_dia = validar_precio(precio_dia)

    def asignar_sucursal(self, sucursal_id: int | None) -> None:
        self.__sucursal_id = sucursal_id

    # ----- serialización ----------------------------------------------------
    def to_dict(self) -> dict:
        return {"id": self.__id, "matricula": self.__matricula, "marca": self.__marca,
                "modelo": self.__modelo, "precioDia": self.__precio_dia,
                "estado": self.__estado.value, "sucursalId": self.__sucursal_id}

    @classmethod
    def from_dict(cls, d: dict) -> Vehiculo:
        return cls(id=d.get("id"), matricula=d["matricula"], marca=d["marca"],
                   modelo=d["modelo"], precio_dia=d["precioDia"],
                   estado=d.get("estado", EstadoVehiculo.DISPONIBLE),
                   sucursal_id=d.get("sucursalId"))

    def __repr__(self) -> str:
        return f"<Vehiculo {self.__matricula} {self.__marca} {self.__modelo} {self.__estado.value}>"


class Sucursal:
    """Oficina de la empresa que dispone de un conjunto de vehículos."""

    def __init__(self, id: int | None, nombre: str, direccion: str):
        self.__id = id
        self.__nombre = texto_obligatorio(nombre, "nombre", 80)
        self.__direccion = texto_obligatorio(direccion, "direccion", 200)
        self.__vehiculos: list[Vehiculo] = []

    @property
    def id(self) -> int | None:
        return self.__id

    @id.setter
    def id(self, valor: int) -> None:
        if self.__id is not None:
            raise DatosInvalidosError("El id de una sucursal no se puede cambiar.")
        self.__id = valor

    @property
    def nombre(self) -> str:
        return self.__nombre

    @property
    def direccion(self) -> str:
        return self.__direccion

    @property
    def vehiculos(self) -> list[Vehiculo]:
        return list(self.__vehiculos)

    def actualizar(self, nombre: str | None = None, direccion: str | None = None) -> None:
        if nombre is not None:
            self.__nombre = texto_obligatorio(nombre, "nombre", 80)
        if direccion is not None:
            self.__direccion = texto_obligatorio(direccion, "direccion", 200)

    def anadir_vehiculo(self, vehiculo: Vehiculo) -> None:
        """+añadirVehiculo(vehiculo): void  (RF06)."""
        if any(v.matricula == vehiculo.matricula for v in self.__vehiculos):
            return  # ya estaba asociado: operación idempotente
        vehiculo.asignar_sucursal(self.__id)
        self.__vehiculos.append(vehiculo)

    def quitar_vehiculo(self, vehiculo: Vehiculo) -> None:
        if vehiculo.estado == EstadoVehiculo.ALQUILADO:
            raise VehiculoNoDisponibleError(
                "No se puede retirar un vehículo que está alquilado.")
        self.__vehiculos = [v for v in self.__vehiculos if v.matricula != vehiculo.matricula]
        vehiculo.asignar_sucursal(None)

    def listar_disponibles(self) -> list[Vehiculo]:
        """+listarDisponibles(): List[Vehiculo]  (RF06 / RF07)."""
        return [v for v in self.__vehiculos if v.esta_disponible()]

    def to_dict(self, incluir_vehiculos: bool = False) -> dict:
        datos = {"id": self.__id, "nombre": self.__nombre, "direccion": self.__direccion,
                 "numeroVehiculos": len(self.__vehiculos)}
        if incluir_vehiculos:
            datos["vehiculos"] = [v.to_dict() for v in self.__vehiculos]
        return datos

    @classmethod
    def from_dict(cls, d: dict) -> Sucursal:
        return cls(id=d.get("id"), nombre=d["nombre"], direccion=d["direccion"])

    def __repr__(self) -> str:
        return f"<Sucursal {self.__id} {self.__nombre}>"

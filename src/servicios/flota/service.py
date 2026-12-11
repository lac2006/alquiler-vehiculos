"""
Lógica de negocio del microservicio de FLOTA (vehículos y sucursales).

Es el ÚNICO dueño del estado de los vehículos. El servicio de alquileres
no modifica vehículos directamente: le pide a este servicio que cambie el
estado (PUT /vehiculos/{id}/estado). El cambio se hace bajo un cerrojo, de
modo que si llegan dos alquileres a la vez para el mismo vehículo solo uno
consigue pasarlo a ALQUILADO; el otro recibe 409 (RNF05).
"""
from __future__ import annotations

from comun.repositorio import Repositorio
from models import (ConflictoError, DatosInvalidosError, EstadoVehiculo,
                    Sucursal, Vehiculo, VehiculoNoDisponibleError)


class ServicioFlota:
    def __init__(self, repo_vehiculos: Repositorio[Vehiculo],
                 repo_sucursales: Repositorio[Sucursal]):
        self._vehiculos = repo_vehiculos
        self._sucursales = repo_sucursales

    # ---------------------------------------------------------- datos de demo
    def crear_datos_demo(self) -> None:
        if len(self._sucursales) > 0:
            return
        madrid = self.crear_sucursal("Madrid Centro", "Calle Gran Vía 1, Madrid")
        bcn = self.crear_sucursal("Barcelona Sants", "Plaça dels Països Catalans s/n, Barcelona")
        valencia = self.crear_sucursal("Valencia Estación del Norte", "Calle de Xàtiva 24, Valencia")
        sevilla = self.crear_sucursal("Sevilla Santa Justa", "Avenida de Kansas City s/n, Sevilla")
        bilbao = self.crear_sucursal("Bilbao Abando", "Plaza Circular 2, Bilbao")
        # (marca, modelo, matrícula, precio por día, sucursal) — turismos y furgonetas
        for marca, modelo, matricula, precio, sucursal in [
            ("Seat", "Ibiza", "1234BCD", 35, madrid),
            ("Ford", "Transit", "5678FGH", 60, madrid),
            ("Toyota", "Corolla", "9012JKL", 45, bcn),
            ("Renault", "Kangoo", "3456MNP", 50, bcn),
            ("Volkswagen", "Golf", "2468CDF", 42, madrid),
            ("Cupra", "Formentor", "1357DFG", 65, bcn),
            ("Peugeot", "208", "8642GHJ", 32, valencia),
            ("Citroën", "Berlingo", "9753HJK", 48, valencia),
            ("Kia", "Sportage", "3141KLM", 58, sevilla),
            ("Mercedes", "Vito", "2718LMN", 75, sevilla),
            ("Hyundai", "Tucson", "1618NPR", 55, bilbao),
            ("Fiat", "Ducato", "4669PRS", 80, bilbao),
            ("Audi", "A4", "6283BRT", 70, madrid),
            ("Peugeot", "208", "5309KRZ", 38, valencia),
        ]:
            self.alta_vehiculo({"matricula": matricula, "marca": marca, "modelo": modelo,
                                "precio_dia": precio, "sucursal_id": sucursal.id})

    # ------------------------------------------------------------ sucursales
    def crear_sucursal(self, nombre: str, direccion: str) -> Sucursal:
        return self._sucursales.guardar(Sucursal(None, nombre, direccion))

    def listar_sucursales(self) -> list[Sucursal]:
        return [self._con_vehiculos(s) for s in self._sucursales.listar()]

    def obtener_sucursal(self, id: int) -> Sucursal:
        return self._con_vehiculos(self._sucursales.obtener_o_error(id, "Sucursal"))

    def modificar_sucursal(self, id: int, nombre: str | None, direccion: str | None) -> Sucursal:
        with self._sucursales.lock:
            sucursal = self._sucursales.obtener_o_error(id, "Sucursal")
            sucursal.actualizar(nombre, direccion)
            self._sucursales.guardar(sucursal)
        return self.obtener_sucursal(id)

    def eliminar_sucursal(self, id: int) -> None:
        sucursal = self.obtener_sucursal(id)
        if sucursal.vehiculos:
            raise ConflictoError("No se puede eliminar una sucursal que tiene vehículos.")
        self._sucursales.eliminar(id)

    def listar_disponibles_sucursal(self, id: int) -> list[Vehiculo]:
        """RF06: vehículos disponibles de una sucursal (Sucursal.listar_disponibles)."""
        return self.obtener_sucursal(id).listar_disponibles()

    def _con_vehiculos(self, sucursal: Sucursal) -> Sucursal:
        """Rellena la agregación Sucursal ◇— Vehiculo con los vehículos guardados."""
        for v in self._vehiculos.listar(lambda v: v.sucursal_id == sucursal.id):
            sucursal.anadir_vehiculo(v)
        return sucursal

    # ------------------------------------------------------------- vehículos
    def alta_vehiculo(self, datos: dict) -> Vehiculo:
        """RF05: dar de alta un vehículo en una sucursal."""
        sucursal = self._sucursales.obtener_o_error(datos["sucursal_id"], "Sucursal")
        vehiculo = Vehiculo(None, datos["matricula"], datos["marca"], datos["modelo"],
                            datos["precio_dia"])
        with self._vehiculos.lock:
            if self._vehiculos.buscar_uno(lambda v: v.matricula == vehiculo.matricula):
                raise ConflictoError(f"Ya existe un vehículo con matrícula {vehiculo.matricula}.")
            sucursal.anadir_vehiculo(vehiculo)          # agregación (asigna sucursal_id)
            return self._vehiculos.guardar(vehiculo)

    def listar_vehiculos(self, solo_disponibles: bool = False, sucursal_id: int | None = None,
                         estado: EstadoVehiculo | None = None) -> list[Vehiculo]:
        """RF07: lista con filtros opcionales."""
        def filtro(v: Vehiculo) -> bool:
            return ((not solo_disponibles or v.esta_disponible())
                    and (sucursal_id is None or v.sucursal_id == sucursal_id)
                    and (estado is None or v.estado == estado))
        return self._vehiculos.listar(filtro)

    def obtener_vehiculo(self, id: int) -> Vehiculo:
        return self._vehiculos.obtener_o_error(id, "Vehículo")

    def modificar_vehiculo(self, id: int, cambios: dict) -> Vehiculo:
        """RF05: modificar. El estado solo se puede poner en MANTENIMIENTO o
        DISPONIBLE desde aquí; ALQUILADO lo gestiona el servicio de alquileres."""
        with self._vehiculos.lock:
            vehiculo = self.obtener_vehiculo(id)
            vehiculo.actualizar(cambios.get("marca"), cambios.get("modelo"),
                                cambios.get("precio_dia"))
            if cambios.get("sucursal_id") is not None:
                sucursal = self._sucursales.obtener_o_error(cambios["sucursal_id"], "Sucursal")
                sucursal.anadir_vehiculo(vehiculo)
            nuevo_estado = cambios.get("estado")
            if nuevo_estado is not None and nuevo_estado != vehiculo.estado:
                if nuevo_estado == EstadoVehiculo.ALQUILADO:
                    raise DatosInvalidosError(
                        "Un vehículo solo pasa a ALQUILADO creando un alquiler (POST /alquileres).")
                if vehiculo.estado == EstadoVehiculo.ALQUILADO:
                    raise VehiculoNoDisponibleError(
                        "El vehículo está alquilado: registra antes la devolución.")
                vehiculo.cambiar_estado(nuevo_estado)
            return self._vehiculos.guardar(vehiculo)

    def baja_vehiculo(self, id: int) -> None:
        """RF05: dar de baja. No se permite si está alquilado."""
        with self._vehiculos.lock:
            vehiculo = self.obtener_vehiculo(id)
            if vehiculo.estado == EstadoVehiculo.ALQUILADO:
                raise VehiculoNoDisponibleError("No se puede dar de baja un vehículo alquilado.")
            self._vehiculos.eliminar(id)

    def cambiar_estado(self, id: int, estado: EstadoVehiculo,
                       sucursal_id: int | None = None) -> Vehiculo:
        """Cambio de estado ATÓMICO usado por el servicio de alquileres.

        Con ``sucursal_id`` el vehículo además se queda en esa sucursal
        (cuando el cliente lo devuelve en una oficina distinta).
        """
        if sucursal_id is not None:
            self._sucursales.obtener_o_error(sucursal_id, "Sucursal")   # 404 si no existe
        with self._vehiculos.lock:
            vehiculo = self.obtener_vehiculo(id)
            vehiculo.cambiar_estado(estado)   # valida la transición (409 si no procede)
            if sucursal_id is not None:
                vehiculo.asignar_sucursal(sucursal_id)
            return self._vehiculos.guardar(vehiculo)

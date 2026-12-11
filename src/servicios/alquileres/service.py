"""
Lógica de negocio del microservicio de ALQUILERES  («ServicioAlquileres»
en los diagramas de secuencia 5.4 y 5.5). Gestiona alquileres y pagos.

Colabora con otros servicios por REST:
  * clientes  -> comprobar que el cliente existe
  * flota     -> consultar el vehículo y cambiar su estado
  * pasarela  -> cobrar (a través de la interfaz PasarelaPago)

Consistencia entre servicios (patrón SAGA con compensación)
-----------------------------------------------------------
Cada servicio tiene su propia base de datos, así que no existe una
transacción global. Para alquilar se sigue este orden:

  1. GET vehículo -> estaDisponible()           (si no: 409)
  2. Crear Alquiler y calcularCoste()
  3. Reservar: PUT estado=ALQUILADO en flota    (atómico; si otro se adelantó: 409)
  4. añadirPago() -> pasarela                   (si se rechaza: COMPENSAR -> estado=DISPONIBLE, 402)
  5. Guardar alquiler -> 201 Created

Respecto al diagrama de secuencia, el paso 3 (cambiarEstado) se adelanta
al pago para que dos peticiones simultáneas no puedan cobrar el mismo
vehículo (RNF05). Si el pago falla se deshace la reserva.
"""
from __future__ import annotations

from datetime import date

from comun.cliente_http import ClienteServicio
from comun.errores import ProhibidoError
from comun.repositorio import Repositorio
from comun.seguridad import UsuarioToken
from models import (Alquiler, DatosInvalidosError, EstadoAlquiler,
                    EstadoVehiculo, MetodoPago, PasarelaPago, Pago, Rol,
                    Vehiculo, VehiculoNoDisponibleError)


class ServicioAlquileres:
    def __init__(self, repo: Repositorio[Alquiler], clientes: ClienteServicio,
                 flota: ClienteServicio, pasarela: PasarelaPago):
        self._repo = repo
        self._clientes = clientes
        self._flota = flota
        self._pasarela = pasarela

    # ------------------------------------------- CU «Alquilar vehículo» (RF08/09)
    def crear_alquiler(self, cliente_id: int, vehiculo_id: int, fecha_inicio: date,
                       fecha_fin: date, metodo_pago: MetodoPago,
                       usuario: UsuarioToken, extras: list | None = None) -> Alquiler:
        if fecha_inicio < date.today():
            raise DatosInvalidosError("La fecha de inicio no puede ser anterior a hoy.")

        # El cliente debe existir (404 si no) — servicio de clientes
        self._clientes.get(f"/clientes/{cliente_id}", token=usuario.token)

        # 1. estaDisponible()
        vehiculo = Vehiculo.from_dict(self._flota.get(f"/vehiculos/{vehiculo_id}",
                                                      token=usuario.token))
        if not vehiculo.esta_disponible():
            raise VehiculoNoDisponibleError(
                f"El vehículo {vehiculo.matricula} no está disponible "
                f"(estado: {vehiculo.estado.value}).")
        # Doble comprobación local de integridad (RNF05)
        if self._repo.buscar_uno(lambda a: a.vehiculo_id == vehiculo_id
                                 and a.estado == EstadoAlquiler.ACTIVO):
            raise VehiculoNoDisponibleError("El vehículo ya tiene un alquiler activo.")

        # 2. «create» Alquiler + calcularCoste()
        alquiler = Alquiler(None, cliente_id, vehiculo, fecha_inicio, fecha_fin,
                            empleado_id=usuario.id, extras=extras)
        alquiler.calcular_coste()

        # 3. cambiarEstado(ALQUILADO) — reserva atómica en el servicio de flota
        self._cambiar_estado_vehiculo(vehiculo_id, EstadoVehiculo.ALQUILADO, usuario)

        # 4. añadirPago() -> Pago.procesar() -> pasarela.cobrar()
        try:
            alquiler.anadir_pago(alquiler.importe_alquiler, metodo_pago, self._pasarela)
        except Exception:
            # Compensación (SAGA): liberar el vehículo y propagar el error
            self._cambiar_estado_vehiculo(vehiculo_id, EstadoVehiculo.DISPONIBLE, usuario)
            raise

        # 5. guardar y devolver 201
        return self._repo.guardar(alquiler)

    # ------------------------------------------- CU «Devolver vehículo» (RF10/11)
    def finalizar_alquiler(self, id: int, fecha_real: date | None,
                           metodo_recargo: MetodoPago, usuario: UsuarioToken,
                           deposito_lleno: bool = True, cargo_danos: float = 0.0,
                           descripcion_danos: str = "",
                           sucursal_devolucion_id: int | None = None) -> Alquiler:
        # Devolución en otra sucursal: comprobar que existe ANTES de cobrar (404 si no)
        if sucursal_devolucion_id is not None:
            self._flota.get(f"/sucursales/{sucursal_devolucion_id}", token=usuario.token)
        with self._repo.lock:
            alquiler = self._repo.obtener_o_error(id, "Alquiler")
            # finalizar(fechaReal): calcula recargo, combustible y daños, y los cobra.
            alquiler.finalizar(fecha_real or date.today(), self._pasarela, metodo_recargo,
                               deposito_lleno=deposito_lleno, cargo_danos=cargo_danos,
                               descripcion_danos=descripcion_danos,
                               sucursal_devolucion_id=sucursal_devolucion_id)
            self._repo.guardar(alquiler)
        # cambiarEstado(DISPONIBLE), y si se devuelve en otra sucursal, el coche se queda allí
        self._cambiar_estado_vehiculo(alquiler.vehiculo_id, EstadoVehiculo.DISPONIBLE, usuario,
                                      sucursal_id=sucursal_devolucion_id)
        return alquiler

    def cancelar_alquiler(self, id: int, usuario: UsuarioToken) -> Alquiler:
        with self._repo.lock:
            alquiler = self._repo.obtener_o_error(id, "Alquiler")
            alquiler.cancelar()
            self._repo.guardar(alquiler)
        self._cambiar_estado_vehiculo(alquiler.vehiculo_id, EstadoVehiculo.DISPONIBLE, usuario)
        return alquiler

    # ------------------------------------------------------ consultas (RF12)
    def listar_alquileres(self, usuario: UsuarioToken, cliente_id: int | None = None,
                          estado: EstadoAlquiler | None = None) -> list[Alquiler]:
        if usuario.rol == Rol.CLIENTE:
            # Un cliente SOLO puede ver su propio historial
            if cliente_id is not None and cliente_id != usuario.id:
                raise ProhibidoError("Solo puedes consultar tu propio historial.")
            cliente_id = usuario.id
        return self._repo.listar(lambda a: (cliente_id is None or a.cliente_id == cliente_id)
                                 and (estado is None or a.estado == estado))

    def obtener_alquiler(self, id: int, usuario: UsuarioToken) -> Alquiler:
        alquiler = self._repo.obtener_o_error(id, "Alquiler")
        if usuario.rol == Rol.CLIENTE and alquiler.cliente_id != usuario.id:
            raise ProhibidoError("Este alquiler no es tuyo.")
        return alquiler

    def listar_pagos(self, id: int) -> list[Pago]:
        return self._repo.obtener_o_error(id, "Alquiler").pagos

    # ----------------------------------------------------------------- aux
    def _cambiar_estado_vehiculo(self, vehiculo_id: int, estado: EstadoVehiculo,
                                 usuario: UsuarioToken, sucursal_id: int | None = None) -> None:
        cuerpo = {"estado": estado.value}
        if sucursal_id is not None:
            cuerpo["sucursalId"] = sucursal_id
        self._flota.put(f"/vehiculos/{vehiculo_id}/estado", json=cuerpo, token=usuario.token)

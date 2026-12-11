"""
API REST del microservicio de FLOTA  (FastAPI).

Vehículos
    GET    /vehiculos[?disponibles=true&sucursalId=1&estado=X]   Autenticado   (RF07)
    GET    /vehiculos/{id}                                         Autenticado
    POST   /vehiculos                                              ADMIN         (RF05)
    PUT    /vehiculos/{id}                                         ADMIN         (RF05)
    DELETE /vehiculos/{id}                                         ADMIN         (RF05)
    PUT    /vehiculos/{id}/estado                                  EMPLEADO, ADMIN
Sucursales
    GET    /sucursales                                             Autenticado
    GET    /sucursales/{id}                                        Autenticado
    GET    /sucursales/{id}/disponibles                            Autenticado   (RF06)
    POST   /sucursales                                             ADMIN         (RF06)
    PUT    /sucursales/{id}                                        ADMIN
    DELETE /sucursales/{id}                                        ADMIN

Arranque individual:  uvicorn servicios.flota.main:crear_app --factory --port 8003
"""
from fastapi import FastAPI, Query, status

from comun.app_base import crear_app_base
from comun.config import Config
from comun.repositorio import Repositorio
from comun.seguridad import Autenticado, SoloAdmin, SoloPersonal
from models import EstadoVehiculo, Sucursal, Vehiculo

from .schemas import (EstadoEntrada, SucursalCambios, SucursalDetalleSalida,
                      SucursalEntrada, SucursalSalida, VehiculoCambios,
                      VehiculoEntrada, VehiculoSalida)
from .service import ServicioFlota

VEHICULOS = "3. Vehículos"
SUCURSALES = "4. Sucursales"


def crear_app(config: Config | None = None) -> FastAPI:
    app = crear_app_base("flota", config, titulo="Servicio de flota",
                         descripcion="Vehículos y sucursales.",
                         etiquetas=[{"name": VEHICULOS}, {"name": SUCURSALES}])
    cfg: Config = app.state.config
    servicio = ServicioFlota(
        Repositorio[Vehiculo]("vehiculos", Vehiculo.to_dict, Vehiculo.from_dict, cfg.data_dir),
        Repositorio[Sucursal]("sucursales", Sucursal.to_dict, Sucursal.from_dict, cfg.data_dir))
    if cfg.datos_demo:
        servicio.crear_datos_demo()
    app.state.servicio = servicio

    # ------------------------------------------------------------ vehículos
    @app.get("/vehiculos", response_model=list[VehiculoSalida], tags=[VEHICULOS],
             summary="Listar vehículos (RF07)")
    def listar_vehiculos(usuario: Autenticado,
                         disponibles: bool = Query(False, description="Solo los DISPONIBLES"),
                         sucursal_id: int | None = Query(None, alias="sucursalId",
                                                         description="Solo los de una sucursal"),
                         estado: EstadoVehiculo | None = Query(None, description="Filtrar por estado")):
        return [v.to_dict() for v in servicio.listar_vehiculos(disponibles, sucursal_id, estado)]

    @app.get("/vehiculos/{id}", response_model=VehiculoSalida, tags=[VEHICULOS],
             summary="Consultar un vehículo")
    def obtener_vehiculo(id: int, usuario: Autenticado):
        return servicio.obtener_vehiculo(id).to_dict()

    @app.post("/vehiculos", response_model=VehiculoSalida, status_code=status.HTTP_201_CREATED,
              tags=[VEHICULOS], summary="Dar de alta un vehículo (RF05) · ADMIN",
              responses={409: {"description": "Matrícula repetida"}})
    def alta_vehiculo(datos: VehiculoEntrada, usuario: SoloAdmin):
        return servicio.alta_vehiculo(datos.model_dump()).to_dict()

    @app.put("/vehiculos/{id}", response_model=VehiculoSalida, tags=[VEHICULOS],
             summary="Modificar un vehículo (RF05) · ADMIN")
    def modificar_vehiculo(id: int, cambios: VehiculoCambios, usuario: SoloAdmin):
        return servicio.modificar_vehiculo(id, cambios.model_dump(exclude_none=True)).to_dict()

    @app.delete("/vehiculos/{id}", status_code=status.HTTP_204_NO_CONTENT, tags=[VEHICULOS],
                summary="Dar de baja un vehículo (RF05) · ADMIN",
                responses={409: {"description": "El vehículo está alquilado"}})
    def baja_vehiculo(id: int, usuario: SoloAdmin):
        servicio.baja_vehiculo(id)

    @app.put("/vehiculos/{id}/estado", response_model=VehiculoSalida, tags=[VEHICULOS],
             summary="Cambiar el estado de un vehículo · EMPLEADO, ADMIN",
             description="Lo usa internamente el servicio de alquileres para reservar y "
                         "liberar vehículos. Normalmente no hace falta llamarlo a mano.")
    def cambiar_estado(id: int, datos: EstadoEntrada, usuario: SoloPersonal):
        return servicio.cambiar_estado(id, datos.estado, datos.sucursal_id).to_dict()

    # ----------------------------------------------------------- sucursales
    @app.get("/sucursales", response_model=list[SucursalSalida], tags=[SUCURSALES],
             summary="Listar sucursales")
    def listar_sucursales(usuario: Autenticado):
        return [s.to_dict() for s in servicio.listar_sucursales()]

    @app.get("/sucursales/{id}", response_model=SucursalDetalleSalida, tags=[SUCURSALES],
             summary="Consultar una sucursal con sus vehículos")
    def obtener_sucursal(id: int, usuario: Autenticado):
        return servicio.obtener_sucursal(id).to_dict(incluir_vehiculos=True)

    @app.get("/sucursales/{id}/disponibles", response_model=list[VehiculoSalida],
             tags=[SUCURSALES], summary="Vehículos disponibles de una sucursal (RF06)")
    def disponibles_sucursal(id: int, usuario: Autenticado):
        return [v.to_dict() for v in servicio.listar_disponibles_sucursal(id)]

    @app.post("/sucursales", response_model=SucursalSalida, status_code=status.HTTP_201_CREATED,
              tags=[SUCURSALES], summary="Crear una sucursal (RF06) · ADMIN")
    def crear_sucursal(datos: SucursalEntrada, usuario: SoloAdmin):
        return servicio.crear_sucursal(datos.nombre, datos.direccion).to_dict()

    @app.put("/sucursales/{id}", response_model=SucursalSalida, tags=[SUCURSALES],
             summary="Modificar una sucursal · ADMIN")
    def modificar_sucursal(id: int, datos: SucursalCambios, usuario: SoloAdmin):
        return servicio.modificar_sucursal(id, datos.nombre, datos.direccion).to_dict()

    @app.delete("/sucursales/{id}", status_code=status.HTTP_204_NO_CONTENT, tags=[SUCURSALES],
                summary="Eliminar una sucursal sin vehículos · ADMIN",
                responses={409: {"description": "La sucursal tiene vehículos"}})
    def eliminar_sucursal(id: int, usuario: SoloAdmin):
        servicio.eliminar_sucursal(id)

    return app

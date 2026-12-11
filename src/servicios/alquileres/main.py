"""
API REST del microservicio de ALQUILERES  (FastAPI).

    POST /alquileres                       EMPLEADO, ADMIN   -> RF08 + RF09
    PUT  /alquileres/{id}/devolver         EMPLEADO, ADMIN   -> RF10 + RF11
    PUT  /alquileres/{id}/cancelar         EMPLEADO, ADMIN
    GET  /alquileres[?clienteId=&estado=]  CLIENTE (solo el suyo), EMPLEADO, ADMIN  -> RF12
    GET  /alquileres/{id}                  CLIENTE (solo el suyo), EMPLEADO, ADMIN
    GET  /alquileres/{id}/pagos            EMPLEADO, ADMIN

Arranque individual:  uvicorn servicios.alquileres.main:crear_app --factory --port 8004
"""
from fastapi import FastAPI, Query, status

from comun.app_base import crear_app_base
from comun.cliente_http import ClienteServicio
from comun.config import Config
from comun.repositorio import Repositorio
from comun.seguridad import Autenticado, SoloPersonal
from models import Alquiler, EstadoAlquiler, PasarelaPago

from .pasarela_http import PasarelaHTTP
from .schemas import (AlquilerEntrada, AlquilerSalida, DevolucionEntrada,
                      PagoSalida)
from .service import ServicioAlquileres

ETIQUETA = "5. Alquileres"


def crear_app(config: Config | None = None, pasarela: PasarelaPago | None = None) -> FastAPI:
    app = crear_app_base("alquileres", config, titulo="Servicio de alquileres",
                         descripcion="Alquileres, devoluciones y pagos.",
                         etiquetas=[{"name": ETIQUETA}])
    cfg: Config = app.state.config
    servicio = ServicioAlquileres(
        Repositorio[Alquiler]("alquileres", Alquiler.to_dict, Alquiler.from_dict, cfg.data_dir),
        ClienteServicio("clientes", cfg.url_clientes, cfg.timeout_http),
        ClienteServicio("flota", cfg.url_flota, cfg.timeout_http),
        pasarela or PasarelaHTTP(cfg.url_pasarela, cfg.clave_pasarela, cfg.timeout_http))
    app.state.servicio = servicio

    @app.post("/alquileres", response_model=AlquilerSalida, status_code=status.HTTP_201_CREATED,
              tags=[ETIQUETA], summary="Alquilar un vehículo (RF08 + RF09) · EMPLEADO, ADMIN",
              description="Comprueba que el vehículo está disponible, calcula el coste "
                          "(días × (precio/día + extras/día), con un 10 % de descuento desde "
                          "7 días), lo cobra y deja el vehículo ALQUILADO.\n\n"
                          "La pasarela simulada rechaza importes de más de 5000 €.",
              responses={402: {"description": "La pasarela ha rechazado el pago"},
                         409: {"description": "El vehículo no está disponible"}})
    def crear_alquiler(datos: AlquilerEntrada, usuario: SoloPersonal):
        alquiler = servicio.crear_alquiler(datos.cliente_id, datos.vehiculo_id,
                                           datos.fecha_inicio, datos.fecha_fin,
                                           datos.metodo_pago, usuario, extras=datos.extras)
        return alquiler.to_dict()

    @app.put("/alquileres/{id}/devolver", response_model=AlquilerSalida, tags=[ETIQUETA],
             summary="Devolver un vehículo (RF10 + RF11) · EMPLEADO, ADMIN",
             description="Si la devolución es posterior a la fecha de fin se cobra un "
                         "recargo: días de retraso × precio/día × 1,5. Además se cobran 40 € "
                         "si el depósito no vuelve lleno y los daños, si los hay. "
                         "El vehículo vuelve a DISPONIBLE, en la sucursal donde se devuelve.",
             responses={402: {"description": "La pasarela ha rechazado el recargo"},
                        409: {"description": "El alquiler no está activo"}})
    def devolver(id: int, usuario: SoloPersonal, datos: DevolucionEntrada | None = None):
        datos = datos or DevolucionEntrada()
        alquiler = servicio.finalizar_alquiler(
            id, datos.fecha_devolucion, datos.metodo_pago_recargo, usuario,
            deposito_lleno=datos.deposito_lleno, cargo_danos=datos.cargo_danos,
            descripcion_danos=datos.descripcion_danos,
            sucursal_devolucion_id=datos.sucursal_devolucion_id)
        return alquiler.to_dict()

    @app.put("/alquileres/{id}/cancelar", response_model=AlquilerSalida, tags=[ETIQUETA],
             summary="Cancelar un alquiler activo · EMPLEADO, ADMIN")
    def cancelar(id: int, usuario: SoloPersonal):
        return servicio.cancelar_alquiler(id, usuario).to_dict()

    @app.get("/alquileres", response_model=list[AlquilerSalida], tags=[ETIQUETA],
             summary="Historial de alquileres (RF12)",
             description="Un CLIENTE solo ve los suyos, aunque no indique clienteId.")
    def listar(usuario: Autenticado,
               cliente_id: int | None = Query(None, alias="clienteId"),
               estado: EstadoAlquiler | None = Query(None)):
        return [a.to_dict() for a in servicio.listar_alquileres(usuario, cliente_id, estado)]

    @app.get("/alquileres/{id}", response_model=AlquilerSalida, tags=[ETIQUETA],
             summary="Consultar un alquiler")
    def obtener(id: int, usuario: Autenticado):
        return servicio.obtener_alquiler(id, usuario).to_dict()

    @app.get("/alquileres/{id}/pagos", response_model=list[PagoSalida], tags=[ETIQUETA],
             summary="Pagos de un alquiler · EMPLEADO, ADMIN")
    def pagos(id: int, usuario: SoloPersonal):
        return [p.to_dict() for p in servicio.listar_pagos(id)]

    return app

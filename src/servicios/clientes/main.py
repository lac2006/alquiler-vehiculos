"""
API REST del microservicio de CLIENTES  (FastAPI).

    POST /clientes                       EMPLEADO, ADMIN    -> RF03 registrar cliente
    GET  /clientes[?dni=]                EMPLEADO, ADMIN    -> listar / buscar por DNI
    GET  /clientes/{id}                  EMPLEADO, ADMIN, o el propio CLIENTE
    PUT  /clientes/{id}                  EMPLEADO, ADMIN    -> RF04 modificar
    POST /internal/clientes/autenticar   X-Internal-Key     -> solo para el servicio auth

Arranque individual:  uvicorn servicios.clientes.main:crear_app --factory --port 8002
"""
from fastapi import Depends, FastAPI, status

from comun.app_base import crear_app_base
from comun.config import Config
from comun.errores import ProhibidoError
from comun.repositorio import Repositorio
from comun.seguridad import Autenticado, SoloPersonal, requiere_clave_interna
from models import Cliente, Rol

from .schemas import (ClienteCambios, ClienteEntrada, ClienteSalida,
                      CredencialesEntrada)
from .service import ServicioClientes

ETIQUETA = "2. Clientes"


def crear_app(config: Config | None = None) -> FastAPI:
    app = crear_app_base("clientes", config, titulo="Servicio de clientes",
                         descripcion="Registro y consulta de clientes.",
                         etiquetas=[{"name": ETIQUETA}])
    cfg: Config = app.state.config
    repo = Repositorio[Cliente]("clientes", lambda c: c.to_dict(incluir_hash=True),
                                Cliente.from_dict, cfg.data_dir)
    servicio = ServicioClientes(repo)
    app.state.servicio = servicio

    @app.post("/clientes", response_model=ClienteSalida, status_code=status.HTTP_201_CREATED,
              tags=[ETIQUETA], summary="Registrar un cliente (RF03) · EMPLEADO, ADMIN",
              responses={409: {"description": "DNI o email ya registrado"}})
    def registrar_cliente(datos: ClienteEntrada, usuario: SoloPersonal):
        return servicio.registrar_cliente(datos.model_dump()).to_dict()

    @app.get("/clientes", response_model=list[ClienteSalida], tags=[ETIQUETA],
             summary="Listar clientes o buscar por DNI · EMPLEADO, ADMIN")
    def listar_clientes(usuario: SoloPersonal, dni: str | None = None):
        return [c.to_dict() for c in servicio.listar_clientes(dni=dni)]

    @app.get("/clientes/{id}", response_model=ClienteSalida, tags=[ETIQUETA],
             summary="Consultar un cliente (RF04) · EMPLEADO, ADMIN o el propio cliente")
    def obtener_cliente(id: int, usuario: Autenticado):
        # Autorización a nivel de objeto: un cliente solo puede ver SU ficha
        if usuario.rol == Rol.CLIENTE and usuario.id != id:
            raise ProhibidoError("Solo puedes consultar tus propios datos.")
        return servicio.obtener_cliente(id).to_dict()

    @app.put("/clientes/{id}", response_model=ClienteSalida, tags=[ETIQUETA],
             summary="Modificar un cliente (RF04) · EMPLEADO, ADMIN")
    def modificar_cliente(id: int, cambios: ClienteCambios, usuario: SoloPersonal):
        return servicio.modificar_cliente(id, cambios.model_dump(exclude_none=True)).to_dict()

    @app.post("/internal/clientes/autenticar", response_model=ClienteSalida,
              include_in_schema=False, dependencies=[Depends(requiere_clave_interna)])
    def autenticar_cliente(datos: CredencialesEntrada):
        return servicio.autenticar(datos.email, datos.password).to_dict()

    return app

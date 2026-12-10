"""
API REST del microservicio de AUTENTICACIÓN  (FastAPI).

    POST /auth/login            Público           -> devuelve el token JWT (RF01)
    GET  /auth/me               Autenticado       -> datos del token actual
    POST /auth/empleados        ADMINISTRADOR     -> alta de empleado/admin
    GET  /auth/empleados        ADMINISTRADOR     -> lista de empleados
    GET  /auth/empleados/{id}   ADMINISTRADOR     -> un empleado

Arranque individual:  uvicorn servicios.auth.main:crear_app --factory --port 8001
"""
from fastapi import FastAPI, status

from comun.app_base import crear_app_base
from comun.cliente_http import ClienteServicio
from comun.config import Config
from comun.errores import ApiError
from comun.repositorio import Repositorio
from comun.seguridad import Autenticado, SoloAdmin
from models import Empleado, Rol

from .schemas import (EmpleadoEntrada, EmpleadoSalida, LoginEntrada,
                      TokenSalida, UsuarioActualSalida)
from .service import ServicioAutenticacion

ETIQUETA = "1. Autenticación"


def crear_app(config: Config | None = None) -> FastAPI:
    app = crear_app_base("auth", config, titulo="Servicio de autenticación",
                         descripcion="Login con JWT y gestión de empleados.",
                         etiquetas=[{"name": ETIQUETA}])
    cfg: Config = app.state.config

    repo = Repositorio[Empleado]("empleados", lambda e: e.to_dict(incluir_hash=True),
                                 Empleado.from_dict, cfg.data_dir)
    clientes = ClienteServicio("clientes", cfg.url_clientes, cfg.timeout_http)
    servicio = ServicioAutenticacion(repo, clientes, app.state.jwt, cfg)
    servicio.crear_datos_iniciales()
    app.state.servicio = servicio

    @app.post("/auth/login", response_model=TokenSalida, tags=[ETIQUETA],
              summary="Iniciar sesión y obtener el token JWT (RF01) · Público",
              description="Copia el **accessToken** de la respuesta y pégalo en el botón "
                          "**Authorize** (arriba a la derecha).\n\nUsuarios de prueba: "
                          "`admin@empresa.com` / `Admin1234` · "
                          "`empleado@empresa.com` / `Empleado123`")
    def login(datos: LoginEntrada):
        return servicio.login(datos.email, datos.password)

    @app.get("/auth/me", response_model=UsuarioActualSalida, tags=[ETIQUETA],
             summary="Datos del usuario del token")
    def yo(usuario: Autenticado):
        return {"id": usuario.id, "nombre": usuario.nombre, "email": usuario.email,
                "rol": usuario.rol}

    @app.post("/auth/empleados", response_model=EmpleadoSalida,
              status_code=status.HTTP_201_CREATED, tags=[ETIQUETA],
              summary="Dar de alta un empleado o administrador · ADMIN")
    def crear_empleado(datos: EmpleadoEntrada, usuario: SoloAdmin):
        if datos.rol == Rol.CLIENTE:
            raise ApiError(400, "Los clientes se dan de alta en POST /clientes.", "DatosInvalidos")
        empleado = servicio.crear_empleado(datos.nombre, datos.email, datos.password,
                                           datos.numero_empleado,
                                           es_administrador=datos.rol == Rol.ADMINISTRADOR)
        return empleado.to_dict()

    @app.get("/auth/empleados", response_model=list[EmpleadoSalida], tags=[ETIQUETA],
             summary="Listar empleados · ADMIN")
    def listar_empleados(usuario: SoloAdmin):
        return [e.to_dict() for e in servicio.listar_empleados()]

    @app.get("/auth/empleados/{id}", response_model=EmpleadoSalida, tags=[ETIQUETA],
             summary="Consultar un empleado · ADMIN")
    def obtener_empleado(id: int, usuario: SoloAdmin):
        return servicio.obtener_empleado(id).to_dict()

    return app

"""
Lógica de negocio del microservicio de AUTENTICACIÓN.

Responsabilidades:
  * Guardar a los empleados y administradores (sus credenciales).
  * Iniciar sesión (RF01): comprueba la contraseña y emite el token JWT.
    - Si el email es de un empleado/administrador, lo valida aquí.
    - Si no, pregunta al servicio de clientes (endpoint interno), porque
      los datos de los clientes pertenecen a ese servicio.
  * Protección frente a fuerza bruta: tras N intentos fallidos seguidos el
    email queda bloqueado unos segundos (429 Too Many Requests).
"""
from __future__ import annotations

import threading
import time

from comun.cliente_http import ClienteServicio
from comun.config import Config
from comun.errores import ApiError, DemasiadosIntentosError
from comun.repositorio import Repositorio
from comun.seguridad import GestorJWT
from models import (Administrador, CredencialesInvalidasError, Empleado,
                    EmailDuplicadoError, Rol, contrasena)
from models.excepciones import ConflictoError


class ServicioAutenticacion:
    def __init__(self, repo_empleados: Repositorio[Empleado], clientes: ClienteServicio,
                 jwt_gestor: GestorJWT, config: Config):
        self._repo = repo_empleados
        self._clientes = clientes
        self._jwt = jwt_gestor
        self._config = config
        self._fallos: dict[str, list[float]] = {}
        self._lock_fallos = threading.Lock()

    # ------------------------------------------------------------------ datos
    def crear_datos_iniciales(self) -> None:
        """Crea el administrador (y un empleado de demo) si no hay ninguno."""
        if len(self._repo) > 0:
            return
        self._repo.guardar(Administrador(None, "Administrador", self._config.admin_email,
                                         "A-001", password=self._config.admin_password))
        if self._config.datos_demo:
            self._repo.guardar(Empleado(None, "Empleado Mostrador", self._config.empleado_email,
                                        "E-001", password=self._config.empleado_password))

    # ------------------------------------------------------------------ login
    def login(self, email: str, password: str) -> dict:
        email = (email or "").strip().lower()
        self._comprobar_bloqueo(email)

        datos_usuario = self._autenticar_personal(email, password)
        if datos_usuario is None:
            datos_usuario = self._autenticar_cliente(email, password)
        if datos_usuario is None:
            self._registrar_fallo(email)
            raise CredencialesInvalidasError("Email o contraseña incorrectos.")

        self._limpiar_fallos(email)
        token = self._jwt.crear_token(datos_usuario["id"], Rol(datos_usuario["rol"]),
                                      datos_usuario["nombre"], datos_usuario["email"])
        return {"accessToken": token, "tokenType": "Bearer",
                "expiresIn": self._jwt.segundos_validez, "usuario": datos_usuario}

    def _autenticar_personal(self, email: str, password: str) -> dict | None:
        empleado = self._repo.buscar_uno(lambda e: e.email == email)
        if empleado is None:
            contrasena.verificar(password or "", contrasena.HASH_SENUELO)  # igualar tiempos
            return None
        return empleado.to_dict() if empleado.autenticar(password) else None

    def _autenticar_cliente(self, email: str, password: str) -> dict | None:
        try:
            return self._clientes.post(
                "/internal/clientes/autenticar",
                json={"email": email, "password": password},
                cabeceras={"X-Internal-Key": self._config.clave_interna})
        except ApiError as e:
            if e.estado in (400, 401, 404, 422):
                return None
            raise

    # ---------------------------------------------------- fuerza bruta (429)
    def _comprobar_bloqueo(self, email: str) -> None:
        ahora = time.monotonic()
        ventana = self._config.bloqueo_login_segundos
        with self._lock_fallos:
            recientes = [t for t in self._fallos.get(email, []) if ahora - t < ventana]
            self._fallos[email] = recientes
            if len(recientes) >= self._config.max_intentos_login:
                espera = int(ventana - (ahora - recientes[0])) + 1
                raise DemasiadosIntentosError(
                    f"Demasiados intentos fallidos. Vuelve a intentarlo en {espera} s.")

    def _registrar_fallo(self, email: str) -> None:
        with self._lock_fallos:
            self._fallos.setdefault(email, []).append(time.monotonic())

    def _limpiar_fallos(self, email: str) -> None:
        with self._lock_fallos:
            self._fallos.pop(email, None)

    # -------------------------------------------------------------- empleados
    def crear_empleado(self, nombre: str, email: str, password: str,
                       numero_empleado: str, es_administrador: bool = False) -> Empleado:
        clase = Administrador if es_administrador else Empleado
        nuevo = clase(None, nombre, email, numero_empleado, password=password)
        with self._repo.lock:
            if self._repo.buscar_uno(lambda e: e.email == nuevo.email):
                raise EmailDuplicadoError(f"Ya existe un empleado con el email {nuevo.email}.")
            if self._repo.buscar_uno(lambda e: e.numero_empleado == nuevo.numero_empleado):
                raise ConflictoError(
                    f"Ya existe el número de empleado {nuevo.numero_empleado}.")
            return self._repo.guardar(nuevo)

    def listar_empleados(self) -> list[Empleado]:
        return self._repo.listar()

    def obtener_empleado(self, id: int) -> Empleado:
        return self._repo.obtener_o_error(id, "Empleado")

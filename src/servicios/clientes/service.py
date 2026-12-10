"""
Lógica de negocio del microservicio de CLIENTES  («ServicioClientes» en
el diagrama de secuencia «Registrar cliente»).
"""
from __future__ import annotations

from comun.repositorio import Repositorio
from models import (Cliente, CredencialesInvalidasError, DniDuplicadoError,
                    EmailDuplicadoError, contrasena)
from models.validaciones import validar_dni


class ServicioClientes:
    def __init__(self, repo: Repositorio[Cliente]):
        self._repo = repo

    # --- CU «Registrar cliente» (RF03) — sigue el diagrama de secuencia 5.3 ---
    def registrar_cliente(self, datos: dict) -> Cliente:
        cliente = self.validar_datos(datos)                  # validarDatos(datos)
        with self._repo.lock:                                # (atómico frente a altas simultáneas)
            if self.existe_dni(cliente.dni):                 # existeDni(dni)
                raise DniDuplicadoError(f"Ya existe un cliente con el DNI {cliente.dni}.")
            if self.existe_email(cliente.email):
                raise EmailDuplicadoError(f"Ya existe un cliente con el email {cliente.email}.")
            return self._repo.guardar(cliente)               # «create» Cliente(datos)

    def validar_datos(self, datos: dict) -> Cliente:
        """Construir el objeto ya valida todos los campos (lanza DatosInvalidosError)."""
        return Cliente(id=None, nombre=datos.get("nombre"), email=datos.get("email"),
                       dni=datos.get("dni"), telefono=datos.get("telefono"),
                       carnet_conducir=datos.get("carnet_conducir"),
                       password=datos.get("password"))

    def existe_dni(self, dni: str) -> bool:
        return self._repo.buscar_uno(lambda c: c.dni == dni) is not None

    def existe_email(self, email: str, excepto_id: int | None = None) -> bool:
        return self._repo.buscar_uno(
            lambda c: c.email == email.lower() and c.id != excepto_id) is not None

    # --- RF04: consultar y modificar ---
    def obtener_cliente(self, id: int) -> Cliente:
        return self._repo.obtener_o_error(id, "Cliente")

    def listar_clientes(self, dni: str | None = None) -> list[Cliente]:
        if dni:
            dni = validar_dni(dni)
            return self._repo.listar(lambda c: c.dni == dni)
        return self._repo.listar()

    def modificar_cliente(self, id: int, cambios: dict) -> Cliente:
        with self._repo.lock:
            cliente = self.obtener_cliente(id)
            if cambios.get("email") and self.existe_email(cambios["email"], excepto_id=id):
                raise EmailDuplicadoError(f"Ya existe un cliente con el email {cambios['email']}.")
            cliente.actualizar(nombre=cambios.get("nombre"), email=cambios.get("email"),
                               telefono=cambios.get("telefono"),
                               carnet_conducir=cambios.get("carnet_conducir"))
            if cambios.get("password"):
                cliente.cambiar_password(cambios["password"])
            return self._repo.guardar(cliente)

    # --- Uso interno (lo llama el servicio de autenticación) ---
    def autenticar(self, email: str, password: str) -> Cliente:
        cliente = self._repo.buscar_uno(lambda c: c.email == (email or "").lower())
        if cliente is None:
            contrasena.verificar(password or "", contrasena.HASH_SENUELO)
        if cliente is None or not cliente.autenticar(password):
            raise CredencialesInvalidasError("Email o contraseña incorrectos.")
        return cliente

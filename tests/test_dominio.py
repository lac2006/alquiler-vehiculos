"""
Tests unitarios de las clases del dominio (sin servidor ni HTTP).

    pytest tests/test_dominio.py
"""
from datetime import date, timedelta

import pytest

from models import (Administrador, Alquiler, AlquilerNoActivoError, Cliente,
                    DatosInvalidosError, Empleado, EstadoAlquiler,
                    EstadoVehiculo, Extra, MetodoPago, PagoRechazadoError,
                    PasarelaSimulada, Rol, Sucursal,
                    TransicionEstadoInvalidaError, Usuario, Vehiculo,
                    VehiculoNoDisponibleError)

HOY = date(2026, 12, 1)


@pytest.fixture
def pasarela():
    return PasarelaSimulada(limite=1000)


@pytest.fixture
def vehiculo():
    return Vehiculo(1, "1234BCD", "Seat", "Ibiza", 40.0)


@pytest.fixture
def cliente():
    return Cliente(1, "Ana Pérez", "ana@correo.com", "12345678Z", "600111222", "B-1",
                   password="Cliente123")


@pytest.fixture
def empleado():
    return Empleado(7, "Jacobo", "jacobo@empresa.com", "E-7", password="Empleado123")


# ------------------------------------------------------------------ Usuario
class TestUsuarios:
    def test_usuario_es_abstracta(self):
        with pytest.raises(TypeError):
            Usuario(1, "x", "x@x.com", password="Abcdefg1")

    def test_herencia_y_roles(self, cliente, empleado):
        admin = Administrador(1, "Laura", "laura@empresa.com", "A-1", password="Admin1234")
        assert isinstance(admin, Empleado) and isinstance(admin, Usuario)
        assert (cliente.rol, empleado.rol, admin.rol) == (Rol.CLIENTE, Rol.EMPLEADO,
                                                          Rol.ADMINISTRADOR)

    def test_password_se_guarda_cifrada(self, cliente):
        assert "Cliente123" not in cliente.password_hash
        assert cliente.autenticar("Cliente123")
        assert not cliente.autenticar("incorrecta")

    def test_hash_no_sale_en_to_dict_por_defecto(self, cliente):
        assert "passwordHash" not in cliente.to_dict()
        assert "passwordHash" in cliente.to_dict(incluir_hash=True)

    @pytest.mark.parametrize("dni", ["12345678A", "1234", "ABCDEFGHI"])
    def test_dni_invalido(self, dni):
        with pytest.raises(DatosInvalidosError):
            Cliente(None, "X", "x@x.com", dni, "600111222", "B", password="Abcdefg1")

    def test_nie_valido(self):
        c = Cliente(None, "X", "x@x.com", "X1234567L", "600111222", "B", password="Abcdefg1")
        assert c.dni == "X1234567L"

    def test_password_debil(self):
        with pytest.raises(DatosInvalidosError):
            Empleado(None, "X", "x@x.com", "E", password="corta")

    def test_atributo_privado_no_accesible(self, cliente):
        with pytest.raises(AttributeError):
            getattr(cliente, "__dni")  # privado (name mangling): solo vía la propiedad
        assert cliente.dni == "12345678Z"

    def test_serializacion_ida_y_vuelta(self, cliente):
        copia = Cliente.from_dict(cliente.to_dict(incluir_hash=True))
        assert copia.dni == cliente.dni and copia.autenticar("Cliente123")


# ----------------------------------------------------------- Vehiculo/Sucursal
class TestFlota:
    def test_matricula_normalizada(self):
        assert Vehiculo(None, "1234-bcd", "Seat", "Ibiza", 30).matricula == "1234BCD"

    def test_matricula_invalida(self):
        with pytest.raises(DatosInvalidosError):
            Vehiculo(None, "ABC123", "Seat", "Ibiza", 30)

    def test_no_se_puede_alquilar_dos_veces(self, vehiculo):
        vehiculo.cambiar_estado(EstadoVehiculo.ALQUILADO)
        with pytest.raises(VehiculoNoDisponibleError):
            vehiculo.cambiar_estado(EstadoVehiculo.ALQUILADO)

    def test_transicion_invalida(self, vehiculo):
        vehiculo.cambiar_estado(EstadoVehiculo.ALQUILADO)
        with pytest.raises(TransicionEstadoInvalidaError):
            vehiculo.cambiar_estado(EstadoVehiculo.MANTENIMIENTO)

    def test_sucursal_lista_solo_disponibles(self, vehiculo):
        suc = Sucursal(1, "Madrid", "Gran Vía 1")
        otro = Vehiculo(2, "5678FGH", "Ford", "Transit", 60)
        suc.anadir_vehiculo(vehiculo)
        suc.anadir_vehiculo(otro)
        otro.cambiar_estado(EstadoVehiculo.MANTENIMIENTO)
        assert suc.listar_disponibles() == [vehiculo]
        assert vehiculo.sucursal_id == 1

    def test_admin_gestiona_flota(self, vehiculo):
        admin = Administrador(1, "Laura", "l@e.com", "A-1", password="Admin1234")
        suc = Sucursal(1, "Madrid", "Gran Vía 1")
        admin.gestionar_flota(suc, vehiculo, "alta")
        admin.gestionar_flota(suc, vehiculo, "mantenimiento")
        assert vehiculo.estado == EstadoVehiculo.MANTENIMIENTO
        admin.gestionar_flota(suc, vehiculo, "baja")
        assert suc.vehiculos == []


# --------------------------------------------------------------- Alquiler
class TestAlquiler:
    def test_coste_dias_por_precio(self, vehiculo):
        a = Alquiler(None, 1, vehiculo, HOY, HOY + timedelta(days=3))
        assert a.calcular_coste() == 120.0

    def test_mismo_dia_cuenta_como_uno(self, vehiculo):
        a = Alquiler(None, 1, vehiculo, HOY, HOY)
        assert a.calcular_coste() == 40.0

    def test_fechas_invertidas(self, vehiculo):
        with pytest.raises(DatosInvalidosError):
            Alquiler(None, 1, vehiculo, HOY, HOY - timedelta(days=1))

    def test_recargo_por_retraso(self, vehiculo):
        a = Alquiler(None, 1, vehiculo, HOY, HOY + timedelta(days=2))
        assert a.calcular_recargo(HOY + timedelta(days=2)) == 0
        assert a.calcular_recargo(HOY + timedelta(days=4)) == 2 * 40 * 1.5

    def test_flujo_completo_empleado(self, empleado, cliente, vehiculo, pasarela):
        a = empleado.registrar_alquiler(cliente, vehiculo, HOY, HOY + timedelta(days=2),
                                        MetodoPago.TARJETA, pasarela)
        assert a.estado == EstadoAlquiler.ACTIVO and vehiculo.estado == EstadoVehiculo.ALQUILADO
        assert len(a.pagos) == 1 and a.importe_pagado == 80.0
        assert cliente.consultar_historial() == [a]

        empleado.registrar_devolucion(a, vehiculo, HOY + timedelta(days=3), pasarela)
        assert a.estado == EstadoAlquiler.FINALIZADO
        assert vehiculo.estado == EstadoVehiculo.DISPONIBLE
        assert a.recargo == 60.0 and a.coste_total == 140.0 and len(a.pagos) == 2

    def test_pago_rechazado_no_altera_nada(self, empleado, cliente, pasarela):
        caro = Vehiculo(9, "9999BBB", "Porsche", "911", 600)
        with pytest.raises(PagoRechazadoError):
            empleado.registrar_alquiler(cliente, caro, HOY, HOY + timedelta(days=5),
                                        MetodoPago.TARJETA, pasarela)
        assert caro.estado == EstadoVehiculo.DISPONIBLE
        assert cliente.consultar_historial() == []

    def test_no_se_devuelve_dos_veces(self, vehiculo, pasarela):
        a = Alquiler(1, 1, vehiculo, HOY, HOY + timedelta(days=1))
        a.finalizar(HOY + timedelta(days=1), pasarela)
        with pytest.raises(AlquilerNoActivoError):
            a.finalizar(HOY + timedelta(days=1), pasarela)

    def test_recargo_rechazado_deja_alquiler_activo(self, pasarela):
        v = Vehiculo(1, "1234BCD", "Seat", "Ibiza", 300)
        a = Alquiler(1, 1, v, HOY, HOY + timedelta(days=1))
        with pytest.raises(PagoRechazadoError):
            a.finalizar(HOY + timedelta(days=10), pasarela)  # 9 × 300 × 1,5 > límite
        assert a.estado == EstadoAlquiler.ACTIVO

    # ----- extras, descuento y cargos al devolver -------------------------
    def test_extras_y_descuento_desde_7_dias(self, vehiculo):
        a = Alquiler(1, 1, vehiculo, HOY, HOY + timedelta(days=7),
                     extras=[Extra.SEGURO_TODO_RIESGO, Extra.GPS, Extra.GPS])
        assert a.extras == [Extra.SEGURO_TODO_RIESGO, Extra.GPS]    # sin repetir
        # 7 × 40 = 280 de coche + 7 × (12 + 5) = 119 de extras = 399, menos el 10 %
        assert a.calcular_coste() == 359.1
        assert a.descuento == 39.9

    def test_sin_descuento_por_debajo_de_7_dias(self, vehiculo):
        a = Alquiler(1, 1, vehiculo, HOY, HOY + timedelta(days=6), extras=["SILLA_INFANTIL"])
        assert a.calcular_coste() == 6 * 40 + 6 * 4
        assert a.descuento == 0

    def test_devolucion_con_combustible_y_danos(self, vehiculo, pasarela):
        a = Alquiler(1, 1, vehiculo, HOY, HOY + timedelta(days=2))
        a.calcular_coste()
        a.anadir_pago(a.importe_alquiler, MetodoPago.TARJETA, pasarela)
        a.finalizar(HOY + timedelta(days=2), pasarela, deposito_lleno=False,
                    cargo_danos=100, descripcion_danos="Rayón en la puerta",
                    sucursal_devolucion_id=3)
        assert (a.recargo, a.cargo_combustible, a.cargo_danos) == (0, 40, 100)
        assert a.coste_total == 80 + 40 + 100 == a.importe_pagado
        assert a.pagos[-1].concepto == "Combustible + Daños: Rayón en la puerta"
        assert a.to_dict()["sucursalDevolucionId"] == 3

    def test_danos_sin_descripcion_o_negativos(self, vehiculo, pasarela):
        a = Alquiler(1, 1, vehiculo, HOY, HOY + timedelta(days=2))
        with pytest.raises(DatosInvalidosError):
            a.finalizar(HOY + timedelta(days=2), pasarela, cargo_danos=50)
        with pytest.raises(DatosInvalidosError):
            a.finalizar(HOY + timedelta(days=2), pasarela, cargo_danos=-5, descripcion_danos="x")
        assert a.estado == EstadoAlquiler.ACTIVO

    def test_lee_alquileres_guardados_antes_de_los_extras(self, vehiculo):
        """Los JSON de versiones anteriores (sin extras ni cargos) se siguen leyendo."""
        a = Alquiler(5, 3, vehiculo, HOY, HOY + timedelta(days=2))
        a.calcular_coste()
        viejo = {k: v for k, v in a.to_dict().items()
                 if k not in ("extras", "importeExtras", "descuento", "importeAlquiler",
                              "cargoCombustible", "cargoDanos", "descripcionDanos",
                              "sucursalDevolucionId")}
        copia = Alquiler.from_dict(viejo)
        assert copia.extras == [] and copia.importe_alquiler == 80

    def test_serializacion_ida_y_vuelta(self, vehiculo, pasarela):
        a = Alquiler(5, 3, vehiculo, HOY, HOY + timedelta(days=2), empleado_id=7)
        a.calcular_coste()
        a.anadir_pago(a.coste_total, MetodoPago.EFECTIVO, pasarela)
        copia = Alquiler.from_dict(a.to_dict())
        assert copia.to_dict() == a.to_dict()

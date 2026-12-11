"""
Tests de INTEGRACIÓN: arrancan los 6 microservicios de verdad (en hilos,
con puertos libres) y prueban la API a través del gateway, igual que lo
haría un usuario real.

    pytest tests/test_api.py
"""
from datetime import date, timedelta

import jwt
import pytest
import requests

import lanzador

HOY = date.today()
SECRETO = "secreto-de-tests-con-mas-de-32-caracteres!!"


# ------------------------------------------------------------------ fixtures
@pytest.fixture(scope="module")
def sistema(tmp_path_factory):
    config, servidores = lanzador.arrancar_todos(
        puertos_aleatorios=True, jwt_secreto=SECRETO, limite_pasarela=1000,
        max_intentos_login=3, data_dir=str(tmp_path_factory.mktemp("datos")))
    url = f"http://127.0.0.1:{servidores['gateway'].puerto}"
    yield url, config, servidores
    lanzador.parar_todos(servidores)


@pytest.fixture(scope="module")
def api(sistema):
    return sistema[0]


def login(api, email, password):
    r = requests.post(f"{api}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['accessToken']}"}


@pytest.fixture(scope="module")
def admin(api):
    return login(api, "admin@empresa.com", "Admin1234")


@pytest.fixture(scope="module")
def empleado(api):
    return login(api, "empleado@empresa.com", "Empleado123")


_contador = iter(range(10_000_000, 99_999_999, 7919))


def nuevo_dni() -> str:
    n = next(_contador)
    return f"{n:08d}{'TRWAGMYFPDXBNJZSQVHLCKE'[n % 23]}"


@pytest.fixture
def cliente(api, empleado):
    """Crea un cliente nuevo y devuelve (datos, cabeceras_de_login)."""
    dni = nuevo_dni()
    datos = {"nombre": "Cliente Test", "email": f"c{dni.lower()}@correo.com",
             "password": "Cliente123", "dni": dni, "telefono": "600111222",
             "carnetConducir": "B-123"}
    r = requests.post(f"{api}/clientes", json=datos, headers=empleado)
    assert r.status_code == 201, r.text
    return r.json(), login(api, datos["email"], "Cliente123")


@pytest.fixture
def vehiculo(api, admin):
    """Da de alta un vehículo nuevo (35 €/día) en la sucursal 1."""
    letras = "BCDFGHJKLMNPRSTVWXYZ"
    n = next(_contador)
    matricula = f"{n % 10000:04d}{letras[n % 20]}{letras[(n // 20) % 20]}{letras[(n // 400) % 20]}"
    r = requests.post(f"{api}/vehiculos", headers=admin, json={
        "matricula": matricula, "marca": "Seat", "modelo": "León",
        "precioDia": 35, "sucursalId": 1})
    assert r.status_code == 201, r.text
    return r.json()


def alquilar(api, cabeceras, cliente_id, vehiculo_id, dias=3, **extra):
    return requests.post(f"{api}/alquileres", headers=cabeceras, json={
        "clienteId": cliente_id, "vehiculoId": vehiculo_id,
        "fechaInicio": str(HOY), "fechaFin": str(HOY + timedelta(days=dias)), **extra})


# ------------------------------------------------------------ autenticación
class TestAutenticacion:
    def test_login_correcto_devuelve_jwt_con_rol(self, api):
        r = requests.post(f"{api}/auth/login",
                          json={"email": "admin@empresa.com", "password": "Admin1234"})
        assert r.status_code == 200
        datos = jwt.decode(r.json()["accessToken"], SECRETO, algorithms=["HS256"],
                           issuer="alquiler-vehiculos/auth")
        assert datos["rol"] == "ADMINISTRADOR" and "exp" in datos

    def test_login_incorrecto(self, api):
        r = requests.post(f"{api}/auth/login",
                          json={"email": "admin@empresa.com", "password": "mala"})
        assert r.status_code == 401

    def test_bloqueo_por_fuerza_bruta(self, api):
        cuerpo = {"email": "victima@empresa.com", "password": "x"}
        codigos = [requests.post(f"{api}/auth/login", json=cuerpo).status_code
                   for _ in range(4)]
        assert codigos == [401, 401, 401, 429]

    def test_sin_token_401(self, api):
        assert requests.get(f"{api}/vehiculos").status_code == 401

    def test_token_manipulado_401(self, api, empleado):
        falso = jwt.encode({"sub": "1", "rol": "ADMINISTRADOR"}, "un-secreto-distinto-que-no-es-el-del-servidor", "HS256")
        r = requests.get(f"{api}/vehiculos", headers={"Authorization": f"Bearer {falso}"})
        assert r.status_code == 401

    def test_token_caducado_401(self, api):
        from comun.seguridad import GestorJWT
        from models import Rol
        caducado = GestorJWT(SECRETO, minutos=-1).crear_token(1, Rol.ADMINISTRADOR, "x", "x@x.com")
        r = requests.get(f"{api}/vehiculos", headers={"Authorization": f"Bearer {caducado}"})
        assert r.status_code == 401 and "caducado" in r.json()["detail"]

    def test_cliente_hace_login_y_ve_sus_datos(self, api, cliente):
        datos, cab = cliente
        me = requests.get(f"{api}/auth/me", headers=cab).json()
        assert me["rol"] == "CLIENTE" and me["id"] == datos["id"]

    def test_admin_crea_empleado(self, api, admin, empleado):
        nuevo = {"nombre": "Hugo", "email": "hugo@empresa.com", "password": "Hugo12345",
                 "numeroEmpleado": "E-099"}
        assert requests.post(f"{api}/auth/empleados", json=nuevo, headers=admin).status_code == 201
        assert requests.post(f"{api}/auth/empleados", json=nuevo, headers=admin).status_code == 409
        assert requests.post(f"{api}/auth/empleados", json=nuevo, headers=empleado).status_code == 403
        login(api, "hugo@empresa.com", "Hugo12345")

    def test_rutas_internas_no_expuestas(self, api):
        r = requests.post(f"{api}/internal/clientes/autenticar",
                          json={"email": "a@a.com", "password": "x"})
        assert r.status_code == 404

    def test_no_se_puede_colar_un_rol(self, api, empleado):
        """Asignación masiva: campos no previstos se rechazan (extra=forbid -> 422)."""
        r = requests.post(f"{api}/clientes", headers=empleado, json={
            "nombre": "X", "email": "x@x.com", "password": "Abcdefg1", "dni": nuevo_dni(),
            "telefono": "600111222", "carnetConducir": "B", "rol": "ADMINISTRADOR"})
        assert r.status_code == 422


# ------------------------------------------------------------------ clientes
class TestClientes:
    def test_registrar_y_consultar(self, api, empleado, cliente):
        datos, _ = cliente
        r = requests.get(f"{api}/clientes/{datos['id']}", headers=empleado)
        assert r.status_code == 200 and r.json()["dni"] == datos["dni"]
        assert "passwordHash" not in r.json()

    def test_dni_duplicado_409(self, api, empleado, cliente):
        datos, _ = cliente
        repetido = {"nombre": "Otro", "email": "otro@x.com", "password": "Abcdefg1",
                    "dni": datos["dni"], "telefono": "600000000", "carnetConducir": "B"}
        r = requests.post(f"{api}/clientes", json=repetido, headers=empleado)
        assert r.status_code == 409 and r.json()["codigo"] == "DniDuplicado"

    def test_datos_invalidos_400(self, api, empleado):
        r = requests.post(f"{api}/clientes", headers=empleado, json={
            "nombre": "X", "email": "no-es-email", "password": "Abcdefg1",
            "dni": "12345678A", "telefono": "1", "carnetConducir": "B"})
        assert r.status_code == 400

    def test_modificar(self, api, empleado, cliente):
        datos, _ = cliente
        r = requests.put(f"{api}/clientes/{datos['id']}", headers=empleado,
                         json={"telefono": "699999999"})
        assert r.status_code == 200 and r.json()["telefono"] == "699999999"

    def test_cliente_no_ve_otros_clientes(self, api, cliente, empleado):
        datos, cab = cliente
        assert requests.get(f"{api}/clientes/{datos['id']}", headers=cab).status_code == 200
        assert requests.get(f"{api}/clientes/{datos['id'] + 999}", headers=cab).status_code == 403
        assert requests.get(f"{api}/clientes", headers=cab).status_code == 403


# --------------------------------------------------------------------- flota
class TestFlota:
    def test_listar_disponibles(self, api, empleado):
        r = requests.get(f"{api}/vehiculos?disponibles=true", headers=empleado)
        assert r.status_code == 200
        assert all(v["estado"] == "DISPONIBLE" for v in r.json())

    def test_solo_admin_da_de_alta(self, api, empleado):
        r = requests.post(f"{api}/vehiculos", headers=empleado, json={
            "matricula": "1111BBB", "marca": "X", "modelo": "Y", "precioDia": 10,
            "sucursalId": 1})
        assert r.status_code == 403

    def test_matricula_duplicada(self, api, admin, vehiculo):
        r = requests.post(f"{api}/vehiculos", headers=admin, json={
            "matricula": vehiculo["matricula"], "marca": "X", "modelo": "Y",
            "precioDia": 10, "sucursalId": 1})
        assert r.status_code == 409

    def test_modificar_y_baja(self, api, admin, vehiculo):
        r = requests.put(f"{api}/vehiculos/{vehiculo['id']}", headers=admin,
                         json={"precioDia": 50, "estado": "MANTENIMIENTO"})
        assert r.json()["precioDia"] == 50 and r.json()["estado"] == "MANTENIMIENTO"
        assert requests.delete(f"{api}/vehiculos/{vehiculo['id']}", headers=admin).status_code == 204
        assert requests.get(f"{api}/vehiculos/{vehiculo['id']}", headers=admin).status_code == 404

    def test_sucursales(self, api, admin, empleado):
        r = requests.post(f"{api}/sucursales", headers=admin,
                          json={"nombre": "Valencia", "direccion": "Calle Colón 1"})
        assert r.status_code == 201
        sid = r.json()["id"]
        requests.post(f"{api}/vehiculos", headers=admin, json={
            "matricula": "7777KKK", "marca": "Kia", "modelo": "Ceed", "precioDia": 30,
            "sucursalId": sid})
        disp = requests.get(f"{api}/sucursales/{sid}/disponibles", headers=empleado).json()
        assert [v["matricula"] for v in disp] == ["7777KKK"]
        # no se borra una sucursal con vehículos
        assert requests.delete(f"{api}/sucursales/{sid}", headers=admin).status_code == 409


# ---------------------------------------------------------------- alquileres
class TestAlquileres:
    def test_alquilar_y_devolver_a_tiempo(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        r = alquilar(api, empleado, datos["id"], vehiculo["id"], dias=3)
        assert r.status_code == 201, r.text
        alq = r.json()
        assert alq["estado"] == "ACTIVO" and alq["costeTotal"] == 105.0
        assert len(alq["pagos"]) == 1 and alq["pagos"][0]["aprobado"]
        v = requests.get(f"{api}/vehiculos/{vehiculo['id']}", headers=empleado).json()
        assert v["estado"] == "ALQUILADO"

        r = requests.put(f"{api}/alquileres/{alq['id']}/devolver", headers=empleado,
                         json={"fechaDevolucion": str(HOY + timedelta(days=3))})
        assert r.status_code == 200
        assert r.json()["estado"] == "FINALIZADO" and r.json()["recargo"] == 0
        v = requests.get(f"{api}/vehiculos/{vehiculo['id']}", headers=empleado).json()
        assert v["estado"] == "DISPONIBLE"

    def test_doble_reserva_409(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        assert alquilar(api, empleado, datos["id"], vehiculo["id"]).status_code == 201
        r = alquilar(api, empleado, datos["id"], vehiculo["id"])
        assert r.status_code == 409 and r.json()["codigo"] == "VehiculoNoDisponible"

    def test_devolucion_tardia_cobra_recargo(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        alq = alquilar(api, empleado, datos["id"], vehiculo["id"], dias=2).json()
        r = requests.put(f"{api}/alquileres/{alq['id']}/devolver", headers=empleado,
                         json={"fechaDevolucion": str(HOY + timedelta(days=4))})
        cuerpo = r.json()
        assert cuerpo["recargo"] == 2 * 35 * 1.5
        assert cuerpo["costeTotal"] == 70 + 105
        pagos = requests.get(f"{api}/alquileres/{alq['id']}/pagos", headers=empleado).json()
        assert [p["concepto"] for p in pagos] == ["Alquiler", "Recargo por devolución tardía"]
        # devolver otra vez -> 409
        r = requests.put(f"{api}/alquileres/{alq['id']}/devolver", headers=empleado, json={})
        assert r.status_code == 409

    def test_extras_se_cobran_al_alquilar(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        r = alquilar(api, empleado, datos["id"], vehiculo["id"], dias=3,
                     extras=["GPS", "SILLA_INFANTIL"])
        assert r.status_code == 201, r.text
        a = r.json()
        assert [x["codigo"] for x in a["extras"]] == ["GPS", "SILLA_INFANTIL"]
        assert a["importeExtras"] == 3 * (5 + 4)
        assert a["importeAlquiler"] == a["importePagado"] == 3 * 35 + 27

    def test_extra_desconocido_422(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        r = alquilar(api, empleado, datos["id"], vehiculo["id"], extras=["JACUZZI"])
        assert r.status_code == 422

    def test_devolucion_en_otra_sucursal_con_cargos(self, api, admin, empleado, cliente, vehiculo):
        datos, _ = cliente
        sid = requests.post(f"{api}/sucursales", headers=admin,
                            json={"nombre": "Málaga María Zambrano",
                                  "direccion": "Explanada de la Estación s/n"}).json()["id"]
        alq = alquilar(api, empleado, datos["id"], vehiculo["id"], dias=2).json()
        r = requests.put(f"{api}/alquileres/{alq['id']}/devolver", headers=empleado, json={
            "fechaDevolucion": str(HOY + timedelta(days=4)), "depositoLleno": False,
            "cargoDanos": 60, "descripcionDanos": "Retrovisor roto",
            "sucursalDevolucionId": sid})
        assert r.status_code == 200, r.text
        cuerpo = r.json()
        assert (cuerpo["recargo"], cuerpo["cargoCombustible"], cuerpo["cargoDanos"]) == (105, 40, 60)
        assert cuerpo["costeTotal"] == 70 + 105 + 40 + 60 == cuerpo["importePagado"]
        v = requests.get(f"{api}/vehiculos/{vehiculo['id']}", headers=empleado).json()
        assert (v["estado"], v["sucursalId"]) == ("DISPONIBLE", sid)   # se queda en Málaga

    def test_devolucion_en_sucursal_inexistente_404(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        alq = alquilar(api, empleado, datos["id"], vehiculo["id"], dias=2).json()
        r = requests.put(f"{api}/alquileres/{alq['id']}/devolver", headers=empleado,
                         json={"sucursalDevolucionId": 9999})
        assert r.status_code == 404
        a = requests.get(f"{api}/alquileres/{alq['id']}", headers=empleado).json()
        assert a["estado"] == "ACTIVO"   # no se ha cobrado ni cerrado nada

    def test_pago_rechazado_libera_el_vehiculo(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        r = alquilar(api, empleado, datos["id"], vehiculo["id"], dias=40)  # 1400 € > límite 1000
        assert r.status_code == 402
        v = requests.get(f"{api}/vehiculos/{vehiculo['id']}", headers=empleado).json()
        assert v["estado"] == "DISPONIBLE"  # compensación SAGA

    def test_cliente_inexistente_404(self, api, empleado, vehiculo):
        assert alquilar(api, empleado, 999999, vehiculo["id"]).status_code == 404

    def test_fecha_pasada_400(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        r = requests.post(f"{api}/alquileres", headers=empleado, json={
            "clienteId": datos["id"], "vehiculoId": vehiculo["id"],
            "fechaInicio": str(HOY - timedelta(days=3)), "fechaFin": str(HOY)})
        assert r.status_code == 400

    def test_cliente_no_puede_alquilar(self, api, cliente, vehiculo):
        datos, cab = cliente
        assert alquilar(api, cab, datos["id"], vehiculo["id"]).status_code == 403

    def test_historial_solo_el_propio(self, api, empleado, cliente, vehiculo):
        datos, cab = cliente
        alquilar(api, empleado, datos["id"], vehiculo["id"])
        propio = requests.get(f"{api}/alquileres", headers=cab).json()
        assert propio and all(a["clienteId"] == datos["id"] for a in propio)
        r = requests.get(f"{api}/alquileres?clienteId={datos['id'] + 1}", headers=cab)
        assert r.status_code == 403
        assert requests.get(f"{api}/alquileres/{propio[0]['id']}/pagos",
                            headers=cab).status_code == 403

    def test_cancelar(self, api, empleado, cliente, vehiculo):
        datos, _ = cliente
        alq = alquilar(api, empleado, datos["id"], vehiculo["id"]).json()
        r = requests.put(f"{api}/alquileres/{alq['id']}/cancelar", headers=empleado)
        assert r.json()["estado"] == "CANCELADO"
        v = requests.get(f"{api}/vehiculos/{vehiculo['id']}", headers=empleado).json()
        assert v["estado"] == "DISPONIBLE"

    def test_alquileres_concurrentes_solo_uno_gana(self, api, empleado, cliente, vehiculo):
        """RNF05 con peticiones simultáneas: solo una puede llevarse el coche."""
        from concurrent.futures import ThreadPoolExecutor
        datos, _ = cliente
        with ThreadPoolExecutor(max_workers=5) as pool:
            codigos = list(pool.map(
                lambda _: alquilar(api, empleado, datos["id"], vehiculo["id"]).status_code,
                range(5)))
        assert codigos.count(201) == 1 and codigos.count(409) == 4


def test_documentacion_swagger(api):
    """/docs (Swagger) y /openapi.json reúnen la API de todos los microservicios."""
    assert "swagger" in requests.get(f"{api}/docs").text.lower()
    spec = requests.get(f"{api}/openapi.json").json()
    for ruta in ("/auth/login", "/clientes", "/vehiculos", "/sucursales", "/alquileres"):
        assert ruta in spec["paths"]
    assert not any(r.startswith("/internal") for r in spec["paths"])
    assert "HTTPBearer" in spec["components"]["securitySchemes"]


def test_cors_activado(api):
    r = requests.options(f"{api}/vehiculos", headers={
        "Origin": "http://localhost:5500", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") in ("*", "http://localhost:5500")


def test_pagina_web(sistema):
    """El servicio web sirve la página (aparte de la API) con su política de seguridad."""
    web = f"http://127.0.0.1:{sistema[2]['web'].puerto}"
    r = requests.get(web + "/")
    assert r.status_code == 200 and "RODA" in r.text and 'id="carrusel"' in r.text
    assert 'id="vistaInicio"' in r.text and 'id="btnEmpezar"' in r.text   # pantalla de inicio
    assert 'id="buscarVehiculo"' in r.text and 'id="ticket"' in r.text     # buscador y resguardo
    assert "default-src 'self'" in r.headers["content-security-policy"]
    for recurso in ("/css/estilos.css", "/js/api.js", "/js/app.js", "/img/fondo-roda.jpg", "/fuentes/dmsans.woff",
                    "/img/coches/seat-ibiza.jpg", "/img/coches/audi-a4.jpg"):   # fotos de los coches
        assert requests.get(web + recurso).status_code == 200
    assert requests.get(web + "/config.js").text.startswith("window.API_URL")


def test_persistencia_en_disco(sistema):
    """Los datos se guardan en DATA_DIR (en Docker: un volumen por servicio)."""
    from pathlib import Path
    _, config, _ = sistema
    ficheros = {p.name for p in Path(config.data_dir).glob("*.json")}
    assert {"empleados.json", "clientes.json", "vehiculos.json",
            "sucursales.json"} <= ficheros

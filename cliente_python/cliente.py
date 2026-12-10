"""
Cliente Python de la API (como el de la práctica 2) y demo guiada para la
presentación (≈1 minuto).

Requiere el sistema en marcha (docker compose up / docker run / lanzador):

    python cliente_python/cliente.py                         # usa http://localhost:8000
    python cliente_python/cliente.py http://192.168.1.34:8000

La URL también se puede indicar con la variable de entorno API_URL.

Recorre los tres casos de uso principales y los errores más importantes
mostrando cada petición HTTP y su respuesta.
"""
import json
import os
import sys
import time
from datetime import date, timedelta

import requests

API = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("API_URL", "http://localhost:8000")).rstrip("/")
HOY = date.today()
SUFIJO = str(int(time.time()))[-5:]   # para poder repetir la demo sin choques


def paso(titulo: str) -> None:
    print(f"\n\033[1;36m▶ {titulo}\033[0m")


def llamar(metodo: str, ruta: str, token: str | None = None, cuerpo: dict | None = None,
           mostrar: tuple[str, ...] | None = None) -> dict | list:
    cab = {"Authorization": f"Bearer {token}"} if token else {}
    r = requests.request(metodo, f"{API}{ruta}", json=cuerpo, headers=cab, timeout=15)
    color = "32" if r.status_code < 400 else "31"
    print(f"  {metodo} {ruta}  ->  \033[{color}m{r.status_code}\033[0m")
    datos = r.json() if r.content else {}
    vista = datos
    if r.status_code >= 400 and isinstance(datos, dict) and "detail" in datos:
        vista = datos["detail"]
    elif mostrar and isinstance(datos, dict):
        vista = {k: datos[k] for k in mostrar if k in datos}
    texto = json.dumps(vista, ensure_ascii=False)
    print("   ", texto[:220] + ("…" if len(texto) > 220 else ""))
    return datos


def dni_valido(n: int) -> str:
    return f"{n:08d}{'TRWAGMYFPDXBNJZSQVHLCKE'[n % 23]}"


def main() -> None:
    print(f"Demo contra {API}")

    paso("1. Inicio de sesión (JWT)")
    admin = llamar("POST", "/auth/login", cuerpo={"email": "admin@empresa.com",
                                                  "password": "Admin1234"},
                   mostrar=("tokenType", "expiresIn", "usuario"))["accessToken"]
    emp = llamar("POST", "/auth/login", cuerpo={"email": "empleado@empresa.com",
                                                "password": "Empleado123"},
                 mostrar=("usuario",))["accessToken"]
    llamar("GET", "/vehiculos")  # sin token -> 401

    paso("2. El administrador da de alta un vehículo (RF05)")
    matricula = f"{SUFIJO[-4:]}BBB"
    v = llamar("POST", "/vehiculos", admin, {"matricula": matricula, "marca": "Seat",
                                             "modelo": "León", "precioDia": 40,
                                             "sucursalId": 1})
    llamar("POST", "/vehiculos", emp, {"matricula": "0000ZZZ", "marca": "X", "modelo": "Y",
                                       "precioDia": 1, "sucursalId": 1})  # empleado -> 403

    paso("3. CU «Registrar cliente» (RF03)")
    dni = dni_valido(int(SUFIJO) * 997)
    cliente = llamar("POST", "/clientes", emp, {
        "nombre": "Teo Losada", "email": f"teo{SUFIJO}@correo.com", "password": "Cliente123",
        "dni": dni, "telefono": "600111222", "carnetConducir": "B-998877"})
    llamar("POST", "/clientes", emp, {
        "nombre": "Duplicado", "email": f"dup{SUFIJO}@correo.com", "password": "Cliente123",
        "dni": dni, "telefono": "600111222", "carnetConducir": "B"})  # DNI repetido -> 409

    paso("4. CU «Alquilar vehículo» (RF08 + RF09)")
    alq = llamar("POST", "/alquileres", emp, {
        "clienteId": cliente["id"], "vehiculoId": v["id"], "fechaInicio": str(HOY),
        "fechaFin": str(HOY + timedelta(days=3)), "metodoPago": "TARJETA"},
        mostrar=("id", "estado", "dias", "costeTotal", "importePagado"))
    llamar("GET", f"/vehiculos/{v['id']}", emp, mostrar=("matricula", "estado"))
    llamar("POST", "/alquileres", emp, {
        "clienteId": cliente["id"], "vehiculoId": v["id"], "fechaInicio": str(HOY),
        "fechaFin": str(HOY + timedelta(days=1))})  # doble reserva -> 409

    paso("5. CU «Devolver vehículo» con 2 días de retraso (RF10 + RF11)")
    llamar("PUT", f"/alquileres/{alq['id']}/devolver", emp,
           {"fechaDevolucion": str(HOY + timedelta(days=5))},
           mostrar=("estado", "costeBase", "recargo", "costeTotal"))
    llamar("GET", f"/alquileres/{alq['id']}/pagos", emp)
    llamar("GET", f"/vehiculos/{v['id']}", emp, mostrar=("matricula", "estado"))

    paso("6. El cliente consulta SU historial (RF12)")
    tok_cli = llamar("POST", "/auth/login", cuerpo={"email": f"teo{SUFIJO}@correo.com",
                                                    "password": "Cliente123"},
                     mostrar=("usuario",))["accessToken"]
    historial = llamar("GET", "/alquileres", tok_cli)
    print(f"    -> {len(historial)} alquiler(es) en su historial")
    llamar("GET", f"/alquileres?clienteId={cliente['id'] + 1}", tok_cli)  # ajeno -> 403

    print("\n\033[1;32m✔ Demo completada\033[0m")


if __name__ == "__main__":
    try:
        main()
    except requests.ConnectionError:
        sys.exit(f"No se puede conectar con {API}. ¿Está el sistema arrancado?")

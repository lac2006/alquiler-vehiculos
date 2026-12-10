"""
Lanzador «todo en uno»: arranca los 7 servicios (6 microservicios + la web)
en un único proceso, cada uno con su propio servidor uvicorn, en su propio
puerto y en su propio hilo.

Se usa en tres situaciones:
  1. Desarrollo local sin Docker:      python src/lanzador.py
  2. Imagen Docker en modo todo-en-uno: docker run -p 8000:8000 -p 8080:8080 alquiler-vehiculos
  3. Tests de integración (puertos libres aleatorios).

Los microservicios internos escuchan solo en 127.0.0.1; desde fuera solo se
puede acceder a la API (gateway, 8000) y a la página web (8080).

En docker-compose.yml cada servicio va en SU PROPIO contenedor
(uvicorn servicios.<nombre>.main:crear_app --factory); este lanzador es
la alternativa sencilla para un solo ordenador.
"""
from __future__ import annotations

import importlib
import logging
import os
import signal
import socket
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comun.config import Config  # noqa: E402

log = logging.getLogger("lanzador")

# (nombre del paquete, puerto por defecto). Los dos últimos son los públicos:
# el gateway (API, 8000) y la página web (8080).
SERVICIOS = [("auth", 8001), ("clientes", 8002), ("flota", 8003),
             ("alquileres", 8004), ("pasarela_pago", 8005), ("gateway", 8000),
             ("web", 8080)]
PUBLICOS = {"gateway", "web"}


@dataclass
class ServicioEnMarcha:
    nombre: str
    puerto: int
    servidor: uvicorn.Server
    hilo: threading.Thread


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _arrancar(nombre: str, app, host: str, puerto: int) -> ServicioEnMarcha:
    servidor = uvicorn.Server(uvicorn.Config(app, host=host, port=puerto,
                                             log_level="warning", lifespan="off"))
    hilo = threading.Thread(target=servidor.run, daemon=True, name=nombre)
    hilo.start()
    limite = time.monotonic() + 15
    while not servidor.started:            # esperar a que acepte conexiones
        if not hilo.is_alive() or time.monotonic() > limite:
            raise RuntimeError(f"No se pudo arrancar '{nombre}' en el puerto {puerto} "
                               f"(¿está ocupado?).")
        time.sleep(0.02)
    return ServicioEnMarcha(nombre, puerto, servidor, hilo)


def arrancar_todos(puertos_aleatorios: bool = False, host_gateway: str = "127.0.0.1",
                   **config_extra) -> tuple[Config, dict[str, ServicioEnMarcha]]:
    """Arranca todos los servicios y devuelve (config, servicios en marcha)."""
    puertos = {n: (_puerto_libre() if puertos_aleatorios else p) for n, p in SERVICIOS}
    url = lambda n: f"http://127.0.0.1:{puertos[n]}"  # noqa: E731
    config = Config.desde_entorno(
        url_auth=url("auth"), url_clientes=url("clientes"), url_flota=url("flota"),
        url_alquileres=url("alquileres"), url_pasarela=url("pasarela_pago"), **config_extra)

    servicios: dict[str, ServicioEnMarcha] = {}
    for nombre, _ in SERVICIOS:
        app = importlib.import_module(f"servicios.{nombre}.main").crear_app(config)
        host = host_gateway if nombre in PUBLICOS else "127.0.0.1"
        servicios[nombre] = _arrancar(nombre, app, host, puertos[nombre])
        log.info("Servicio %-14s escuchando en %s:%s", nombre, host, puertos[nombre])
    return config, servicios


def parar_todos(servicios: dict[str, ServicioEnMarcha]) -> None:
    for s in servicios.values():
        s.servidor.should_exit = True
    for s in servicios.values():
        s.hilo.join(timeout=5)


def main() -> None:
    host = os.environ.get("GATEWAY_HOST", "127.0.0.1")
    _, servicios = arrancar_todos(host_gateway=host)
    print("\n  Sistema de alquiler de vehículos en marcha")
    print(f"  API (gateway):    http://localhost:{servicios['gateway'].puerto}")
    print(f"  Documentación:    http://localhost:{servicios['gateway'].puerto}/docs")
    print(f"  Página web:       http://localhost:{servicios['web'].puerto}")
    print("  Ctrl+C para parar\n", flush=True)
    parada = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: parada.set())
    signal.signal(signal.SIGINT, lambda *_: parada.set())
    while not parada.is_set():
        parada.wait(0.5)   # espera corta: en Windows Ctrl+C se atiende entre esperas
    parar_todos(servicios)


if __name__ == "__main__":
    main()

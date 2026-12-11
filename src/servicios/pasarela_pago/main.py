"""
Microservicio que SIMULA la pasarela de pago externa  (FastAPI).

En la realidad sería un proveedor externo (Stripe, Redsys...). Lo
simulamos para poder ejecutar todo el sistema sin depender de terceros.
Como los proveedores reales, se protege con una API key (X-Api-Key).
El gateway NO lo expone: solo lo usa el servicio de alquileres.

    POST /cobros    X-Api-Key   {importe, metodo, concepto} -> {aprobado, referencia, motivo}
    GET  /cobros    X-Api-Key   lista de cobros recibidos (para depurar)

Regla de la simulación: aprueba cualquier importe hasta PAYMENT_LIMIT
(5000 € por defecto) y rechaza los superiores. Así se puede demostrar el
flujo alternativo «pago rechazado».

Arranque individual:  uvicorn servicios.pasarela_pago.main:crear_app --factory --port 8005
"""
import hmac
import threading
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, Request
from pydantic import Field

from comun.app_base import Esquema, Salida, crear_app_base
from comun.config import Config
from comun.errores import NoAutenticadoError
from models import MetodoPago, PasarelaSimulada


class CobroEntrada(Esquema):
    importe: float = Field(gt=0)
    metodo: MetodoPago
    concepto: str = ""


class CobroSalida(Salida):
    aprobado: bool
    referencia: str | None = None
    motivo: str | None = None


def _requiere_api_key(request: Request, x_api_key: str = Header(default="", alias="X-Api-Key")):
    esperada = request.app.state.config.clave_pasarela
    if not hmac.compare_digest(x_api_key.encode(), esperada.encode()):
        raise NoAutenticadoError("API key de la pasarela incorrecta.")


def crear_app(config: Config | None = None) -> FastAPI:
    app = crear_app_base("pasarela_pago", config, titulo="Pasarela de pago (simulada)",
                         descripcion="Sistema externo simulado. Requiere X-Api-Key.")
    cfg: Config = app.state.config
    motor = PasarelaSimulada(limite=cfg.limite_pasarela)
    registro: list[dict] = []
    lock = threading.Lock()

    @app.post("/cobros", response_model=CobroSalida, dependencies=[Depends(_requiere_api_key)])
    def cobrar(datos: CobroEntrada):
        resultado = motor.cobrar(datos.importe, datos.metodo, datos.concepto)
        respuesta = {"aprobado": resultado.aprobado, "referencia": resultado.referencia,
                     "motivo": resultado.motivo}
        with lock:
            registro.append({**respuesta, "importe": datos.importe,
                             "metodo": datos.metodo.value, "concepto": datos.concepto,
                             "fecha": datetime.now(timezone.utc).isoformat()})
        return respuesta

    @app.get("/cobros", dependencies=[Depends(_requiere_api_key)])
    def listar():
        with lock:
            return list(registro)

    return app

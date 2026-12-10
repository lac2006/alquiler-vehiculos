"""
Adaptador que conecta el dominio con la pasarela de pago REAL (externa).

Implementa la interfaz ``PasarelaPago`` del dominio llamando por HTTP al
microservicio ``pasarela_pago`` (patrón Adaptador + Inversión de
Dependencias: la clase Pago no sabe que por debajo hay una llamada HTTP).
"""
from __future__ import annotations

from comun.cliente_http import ClienteServicio
from comun.errores import ApiError
from models import MetodoPago, PasarelaPago, ResultadoCobro


class PasarelaHTTP(PasarelaPago):
    def __init__(self, url: str, api_key: str, timeout: float = 5.0):
        self._cliente = ClienteServicio("pasarela de pago", url, timeout)
        self._api_key = api_key

    def cobrar(self, importe: float, metodo: MetodoPago, concepto: str = "") -> ResultadoCobro:
        try:
            r = self._cliente.post("/cobros", json={"importe": importe,
                                                    "metodo": MetodoPago(metodo).value,
                                                    "concepto": concepto},
                                   cabeceras={"X-Api-Key": self._api_key})
        except ApiError as e:
            if e.estado == 503:
                raise  # pasarela caída: se propaga como 503
            return ResultadoCobro(False, motivo=e.mensaje)
        return ResultadoCobro(bool(r.get("aprobado")), r.get("referencia"), r.get("motivo"))

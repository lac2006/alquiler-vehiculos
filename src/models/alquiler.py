"""
Alquiler y Pago.

Relaciones del diagrama:
  * Cliente  1 —— 0..* Alquiler   (asociación "realiza")
  * Empleado 1 —— 0..* Alquiler   (asociación "gestiona")
  * Vehiculo 1 —— 0..* Alquiler   (asociación "se alquila")
  * Alquiler ◆—— 1..*  Pago       (COMPOSICIÓN "se paga con")

Composición: el Alquiler *crea y posee* sus pagos. Un Pago no existe fuera
de su alquiler: solo se crea a través de ``Alquiler.anadir_pago()`` y se
consulta a través de ``GET /alquileres/{id}/pagos``.

Nota de arquitectura (microservicios): Cliente y Empleado viven en otros
servicios, así que el alquiler guarda su *id* (referencia entre agregados).
Del vehículo guarda una "foto" (matrícula, modelo y precio por día en el
momento del alquiler), para que un cambio de precio posterior no altere
alquileres ya firmados.

Cómo se calcula el importe:
  * al alquilar:   días × (precio por día + extras por día) − descuento
                   (10 % si el alquiler dura 7 días o más);
  * al devolver:   recargo por retraso (días × precio por día × 1,5)
                   + cargo de combustible si no vuelve lleno + daños.
"""
from __future__ import annotations

from datetime import date

from .enums import EstadoAlquiler, Extra, MetodoPago
from .excepciones import (AlquilerNoActivoError, DatosInvalidosError,
                          PagoRechazadoError)
from .pasarela import PasarelaPago
from .validaciones import euros, validar_precio
from .vehiculo import Vehiculo


# --------------------------------------------------------------------------- #
#  Pago                                                                        #
# --------------------------------------------------------------------------- #
class Pago:
    """Un cobro asociado a un alquiler (importe del alquiler o recargo)."""

    def __init__(self, id: int, importe: float, metodo: MetodoPago,
                 concepto: str = "", fecha: date | None = None,
                 pasarela: PasarelaPago | None = None,
                 referencia: str | None = None, aprobado: bool | None = None):
        self.__id = id
        self.__importe = validar_precio(importe, "importe")
        self.__metodo = MetodoPago(metodo)
        self.__concepto = concepto
        self.__fecha = fecha or date.today()
        self.__pasarela = pasarela
        self.__referencia = referencia
        self.__aprobado = aprobado
        self.__motivo_rechazo: str | None = None

    @property
    def id(self) -> int:
        return self.__id

    @property
    def importe(self) -> float:
        return self.__importe

    @property
    def metodo(self) -> MetodoPago:
        return self.__metodo

    @property
    def fecha(self) -> date:
        return self.__fecha

    @property
    def concepto(self) -> str:
        return self.__concepto

    @property
    def referencia(self) -> str | None:
        return self.__referencia

    @property
    def aprobado(self) -> bool | None:
        return self.__aprobado

    @property
    def motivo_rechazo(self) -> str | None:
        return self.__motivo_rechazo

    def procesar(self) -> bool:
        """+procesar(): bool — envía el cobro a la pasarela de pago.

        Es idempotente: si el pago ya se procesó, no se vuelve a cobrar.
        """
        if self.__aprobado is not None:
            return self.__aprobado
        if self.__pasarela is None:
            raise DatosInvalidosError("El pago no tiene pasarela asignada.")
        resultado = self.__pasarela.cobrar(self.__importe, self.__metodo, self.__concepto)
        self.__aprobado = resultado.aprobado
        self.__referencia = resultado.referencia
        self.__motivo_rechazo = resultado.motivo
        return self.__aprobado

    def to_dict(self) -> dict:
        return {"id": self.__id, "importe": self.__importe, "metodo": self.__metodo.value,
                "concepto": self.__concepto, "fecha": self.__fecha.isoformat(),
                "referencia": self.__referencia, "aprobado": self.__aprobado}

    @classmethod
    def from_dict(cls, d: dict) -> Pago:
        return cls(id=d["id"], importe=d["importe"], metodo=d["metodo"],
                   concepto=d.get("concepto", ""), fecha=date.fromisoformat(d["fecha"]),
                   referencia=d.get("referencia"), aprobado=d.get("aprobado"))

    def __repr__(self) -> str:
        return f"<Pago {self.__id} {self.__importe:.2f}€ {self.__metodo.value}>"


# --------------------------------------------------------------------------- #
#  Alquiler                                                                    #
# --------------------------------------------------------------------------- #
class Alquiler:
    """Alquiler de un vehículo por parte de un cliente entre dos fechas."""

    #: Penalización por cada día de retraso: precio/día × FACTOR_RECARGO (RF11).
    FACTOR_RECARGO = 1.5
    #: Extras y seguros: (nombre, precio por día).
    EXTRAS: dict[Extra, tuple[str, float]] = {
        Extra.SEGURO_TODO_RIESGO: ("Seguro a todo riesgo", 12.0),
        Extra.CONDUCTOR_ADICIONAL: ("Conductor adicional", 6.0),
        Extra.GPS: ("GPS", 5.0),
        Extra.SILLA_INFANTIL: ("Silla infantil", 4.0),
    }
    #: Descuento por alquiler largo: 10 % a partir de 7 días.
    DIAS_DESCUENTO = 7
    PORCENTAJE_DESCUENTO = 0.10
    #: Cargo fijo si el coche vuelve sin el depósito lleno.
    CARGO_COMBUSTIBLE = 40.0
    #: Importe máximo de daños que se puede cobrar en una devolución.
    MAX_DANOS = 5000.0

    def __init__(self, id: int | None, cliente_id: int, vehiculo: Vehiculo,
                 fecha_inicio: date, fecha_fin: date, empleado_id: int | None = None,
                 extras: list[Extra] | None = None):
        if not isinstance(fecha_inicio, date) or not isinstance(fecha_fin, date):
            raise DatosInvalidosError("Las fechas de inicio y fin son obligatorias.")
        if fecha_fin < fecha_inicio:
            raise DatosInvalidosError("La fecha de fin no puede ser anterior a la de inicio.")
        if cliente_id is None:
            raise DatosInvalidosError("El alquiler necesita un cliente.")
        self.__id = id
        self.__cliente_id = cliente_id
        self.__empleado_id = empleado_id
        # "Foto" del vehículo en el momento del alquiler
        self.__vehiculo_id = vehiculo.id
        self.__matricula = vehiculo.matricula
        self.__marca = vehiculo.marca
        self.__modelo = vehiculo.modelo
        self.__precio_dia = vehiculo.precio_dia
        self.__fecha_inicio = fecha_inicio
        self.__fecha_fin = fecha_fin
        self.__fecha_devolucion_real: date | None = None
        self.__estado = EstadoAlquiler.ACTIVO
        # extras sin repetir y en el orden del catálogo
        elegidos = {Extra(e) for e in (extras or [])}
        self.__extras = [e for e in self.EXTRAS if e in elegidos]
        self.__coste_base = 0.0
        self.__importe_extras = 0.0
        self.__descuento = 0.0
        self.__recargo = 0.0
        self.__cargo_combustible = 0.0
        self.__cargo_danos = 0.0
        self.__descripcion_danos = ""
        self.__sucursal_devolucion_id: int | None = None
        self.__coste_total = 0.0
        self.__pagos: list[Pago] = []  # composición

    # ----- propiedades -----------------------------------------------------
    @property
    def id(self) -> int | None:
        return self.__id

    @id.setter
    def id(self, valor: int) -> None:
        if self.__id is not None:
            raise DatosInvalidosError("El id de un alquiler no se puede cambiar.")
        self.__id = valor

    @property
    def cliente_id(self) -> int:
        return self.__cliente_id

    @property
    def empleado_id(self) -> int | None:
        return self.__empleado_id

    @property
    def vehiculo_id(self) -> int | None:
        return self.__vehiculo_id

    @property
    def fecha_inicio(self) -> date:
        return self.__fecha_inicio

    @property
    def fecha_fin(self) -> date:
        return self.__fecha_fin

    @property
    def fecha_devolucion_real(self) -> date | None:
        return self.__fecha_devolucion_real

    @property
    def estado(self) -> EstadoAlquiler:
        return self.__estado

    @property
    def coste_total(self) -> float:
        return self.__coste_total

    @property
    def recargo(self) -> float:
        return self.__recargo

    @property
    def extras(self) -> list[Extra]:
        return list(self.__extras)

    @property
    def descuento(self) -> float:
        return self.__descuento

    @property
    def cargo_combustible(self) -> float:
        return self.__cargo_combustible

    @property
    def cargo_danos(self) -> float:
        return self.__cargo_danos

    @property
    def importe_alquiler(self) -> float:
        """Lo que se cobra al alquilar: vehículo + extras − descuento."""
        return round(self.__coste_base + self.__importe_extras - self.__descuento, 2)

    @property
    def cargos_devolucion(self) -> float:
        """Lo que se cobra al devolver: recargo + combustible + daños."""
        return round(self.__recargo + self.__cargo_combustible + self.__cargo_danos, 2)

    @property
    def pagos(self) -> list[Pago]:
        return list(self.__pagos)

    @property
    def importe_pagado(self) -> float:
        return round(sum(p.importe for p in self.__pagos if p.aprobado), 2)

    @property
    def dias(self) -> int:
        """Días facturables. Devolver el mismo día cuenta como 1 día."""
        return max(1, (self.__fecha_fin - self.__fecha_inicio).days)

    # ----- comportamiento ---------------------------------------------------
    def calcular_coste(self) -> float:
        """+calcularCoste(): float — importe del alquiler (RF08).

        días × precio por día, más los extras (también por día), menos un
        10 % de descuento si el alquiler dura 7 días o más.
        """
        self.__coste_base = round(self.dias * self.__precio_dia, 2)
        self.__importe_extras = round(
            self.dias * sum(self.EXTRAS[e][1] for e in self.__extras), 2)
        subtotal = self.__coste_base + self.__importe_extras
        self.__descuento = (round(subtotal * self.PORCENTAJE_DESCUENTO, 2)
                            if self.dias >= self.DIAS_DESCUENTO else 0.0)
        self.__coste_total = round(self.importe_alquiler + self.cargos_devolucion, 2)
        return self.importe_alquiler

    def calcular_recargo(self, fecha_real: date | None = None) -> float:
        """+calcularRecargo(): float — días de retraso × precio/día × 1,5 (RF11)."""
        fecha = fecha_real or self.__fecha_devolucion_real
        if fecha is None:
            return 0.0
        dias_retraso = (fecha - self.__fecha_fin).days
        if dias_retraso <= 0:
            return 0.0
        return round(dias_retraso * self.__precio_dia * self.FACTOR_RECARGO, 2)

    def anadir_pago(self, importe: float, metodo: MetodoPago,
                    pasarela: PasarelaPago, concepto: str = "Alquiler") -> Pago:
        """+añadirPago(importe, metodo): Pago

        Crea el Pago (composición), lo procesa con la pasarela y, si se
        aprueba, lo añade a la lista. Si se rechaza lanza PagoRechazadoError
        y el alquiler no cambia.
        """
        pago = Pago(id=len(self.__pagos) + 1, importe=importe, metodo=metodo,
                    concepto=concepto, pasarela=pasarela)
        if not pago.procesar():
            raise PagoRechazadoError(
                f"La pasarela ha rechazado el pago de {euros(pago.importe)}: "
                f"{pago.motivo_rechazo or 'motivo no especificado'}")
        self.__pagos.append(pago)
        return pago

    def finalizar(self, fecha_real: date, pasarela: PasarelaPago,
                  metodo_recargo: MetodoPago = MetodoPago.TARJETA,
                  deposito_lleno: bool = True, cargo_danos: float = 0.0,
                  descripcion_danos: str = "",
                  sucursal_devolucion_id: int | None = None) -> None:
        """+finalizar(fechaReal): void  (RF10 + RF11)

        Calcula lo que hay que cobrar al devolver (recargo por retraso,
        combustible si no vuelve lleno y daños) y, si hay algo, lo cobra
        ANTES de cambiar el estado: si el cobro falla, el alquiler sigue ACTIVO.
        """
        if self.__estado != EstadoAlquiler.ACTIVO:
            raise AlquilerNoActivoError(
                f"El alquiler {self.__id} no está activo (estado: {self.__estado.value}).")
        if fecha_real < self.__fecha_inicio:
            raise DatosInvalidosError(
                "La fecha de devolución no puede ser anterior a la de inicio.")
        try:
            cargo_danos = round(float(cargo_danos or 0), 2)
        except (TypeError, ValueError):
            raise DatosInvalidosError("El importe de los daños debe ser un número.") from None
        if cargo_danos < 0 or cargo_danos > self.MAX_DANOS:
            raise DatosInvalidosError(
                f"El importe de los daños debe estar entre 0 y {euros(self.MAX_DANOS)}.")
        descripcion_danos = (descripcion_danos or "").strip()
        if cargo_danos > 0 and not descripcion_danos:
            raise DatosInvalidosError("Describe los daños que se cobran.")

        recargo = self.calcular_recargo(fecha_real)
        combustible = 0.0 if deposito_lleno else self.CARGO_COMBUSTIBLE
        conceptos = [texto for importe, texto in (
            (recargo, "Recargo por devolución tardía"),
            (combustible, "Combustible"),
            (cargo_danos, f"Daños: {descripcion_danos}")) if importe > 0]
        total = round(recargo + combustible + cargo_danos, 2)
        if total > 0:
            self.anadir_pago(total, metodo_recargo, pasarela, concepto=" + ".join(conceptos))
        self.__recargo = recargo
        self.__cargo_combustible = combustible
        self.__cargo_danos = cargo_danos
        self.__descripcion_danos = descripcion_danos if cargo_danos > 0 else ""
        self.__sucursal_devolucion_id = sucursal_devolucion_id
        self.__fecha_devolucion_real = fecha_real
        self.__estado = EstadoAlquiler.FINALIZADO
        self.calcular_coste()

    def cancelar(self) -> None:
        """Cancela un alquiler activo (estado CANCELADO del enumerado)."""
        if self.__estado != EstadoAlquiler.ACTIVO:
            raise AlquilerNoActivoError(
                f"Solo se pueden cancelar alquileres activos (estado: {self.__estado.value}).")
        self.__estado = EstadoAlquiler.CANCELADO

    # ----- serialización ----------------------------------------------------
    def to_dict(self) -> dict:
        fdr = self.__fecha_devolucion_real
        return {
            "id": self.__id,
            "clienteId": self.__cliente_id,
            "empleadoId": self.__empleado_id,
            "vehiculo": {"id": self.__vehiculo_id, "matricula": self.__matricula,
                         "marca": self.__marca, "modelo": self.__modelo,
                         "precioDia": self.__precio_dia},
            "fechaInicio": self.__fecha_inicio.isoformat(),
            "fechaFin": self.__fecha_fin.isoformat(),
            "fechaDevolucionReal": fdr.isoformat() if fdr else None,
            "estado": self.__estado.value,
            "dias": self.dias,
            "costeBase": self.__coste_base,
            "extras": [{"codigo": e.value, "nombre": self.EXTRAS[e][0],
                        "precioDia": self.EXTRAS[e][1],
                        "importe": round(self.dias * self.EXTRAS[e][1], 2)}
                       for e in self.__extras],
            "importeExtras": self.__importe_extras,
            "descuento": self.__descuento,
            "importeAlquiler": self.importe_alquiler,
            "recargo": self.__recargo,
            "cargoCombustible": self.__cargo_combustible,
            "cargoDanos": self.__cargo_danos,
            "descripcionDanos": self.__descripcion_danos,
            "sucursalDevolucionId": self.__sucursal_devolucion_id,
            "costeTotal": self.__coste_total,
            "importePagado": self.importe_pagado,
            "pagos": [p.to_dict() for p in self.__pagos],
        }

    @classmethod
    def from_dict(cls, d: dict) -> Alquiler:
        """Reconstruye un alquiler guardado (lo usa el repositorio)."""
        vehiculo = Vehiculo.from_dict(d["vehiculo"])
        a = cls(id=d.get("id"), cliente_id=d["clienteId"], vehiculo=vehiculo,
                fecha_inicio=date.fromisoformat(d["fechaInicio"]),
                fecha_fin=date.fromisoformat(d["fechaFin"]),
                empleado_id=d.get("empleadoId"),
                extras=[x["codigo"] for x in d.get("extras", [])])
        fdr = d.get("fechaDevolucionReal")
        a.__fecha_devolucion_real = date.fromisoformat(fdr) if fdr else None
        a.__estado = EstadoAlquiler(d["estado"])
        a.__coste_base = d.get("costeBase", 0.0)
        a.__importe_extras = d.get("importeExtras", 0.0)   # datos antiguos: sin extras
        a.__descuento = d.get("descuento", 0.0)
        a.__recargo = d.get("recargo", 0.0)
        a.__cargo_combustible = d.get("cargoCombustible", 0.0)
        a.__cargo_danos = d.get("cargoDanos", 0.0)
        a.__descripcion_danos = d.get("descripcionDanos", "")
        a.__sucursal_devolucion_id = d.get("sucursalDevolucionId")
        a.__coste_total = d.get("costeTotal", 0.0)
        a.__pagos = [Pago.from_dict(p) for p in d.get("pagos", [])]
        return a

    def __repr__(self) -> str:
        return (f"<Alquiler {self.__id} cliente={self.__cliente_id} "
                f"vehiculo={self.__matricula} {self.__estado.value}>")

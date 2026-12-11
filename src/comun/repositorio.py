"""
Repositorio genérico (patrón Repository).

Cada microservicio tiene SU PROPIO repositorio y sus propios datos
(patrón «Database per service»): ningún servicio lee los datos de otro
directamente, solo a través de su API REST.

Guarda los objetos en memoria y, si se indica un directorio (DATA_DIR),
los persiste en un fichero JSON (en Docker: un volumen por servicio).
Es seguro con varios hilos gracias a un RLock.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Callable, Generic, TypeVar

from models.excepciones import RecursoNoEncontradoError

T = TypeVar("T")


class Repositorio(Generic[T]):
    def __init__(self, nombre: str, serializar: Callable[[T], dict],
                 deserializar: Callable[[dict], T], data_dir: str | None = None):
        self._nombre = nombre
        self._serializar = serializar
        self._deserializar = deserializar
        self._datos: dict[int, dict] = {}
        self._siguiente_id = 1
        self.lock = threading.RLock()  # público: los servicios lo usan en operaciones compuestas
        self._fichero = Path(data_dir) / f"{nombre}.json" if data_dir else None
        self._cargar()

    # ----- persistencia en fichero -------------------------------------------
    def _cargar(self) -> None:
        if self._fichero and self._fichero.exists():
            contenido = json.loads(self._fichero.read_text(encoding="utf-8"))
            self._datos = {int(k): v for k, v in contenido["datos"].items()}
            self._siguiente_id = contenido["siguiente_id"]

    def _volcar(self) -> None:
        if not self._fichero:
            return
        self._fichero.parent.mkdir(parents=True, exist_ok=True)
        contenido = {"siguiente_id": self._siguiente_id, "datos": self._datos}
        # Escritura atómica: fichero temporal + rename (no se corrompe si se corta)
        fd, tmp = tempfile.mkstemp(dir=self._fichero.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(contenido, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self._fichero)

    # ----- operaciones CRUD ---------------------------------------------------
    def guardar(self, obj: T) -> T:
        """Inserta (si no tiene id) o actualiza el objeto."""
        with self.lock:
            if getattr(obj, "id") is None:
                obj.id = self._siguiente_id
                self._siguiente_id += 1
            self._datos[obj.id] = self._serializar(obj)
            self._volcar()
            return obj

    def obtener(self, id: int) -> T | None:
        with self.lock:
            datos = self._datos.get(int(id))
            return self._deserializar(datos) if datos else None

    def obtener_o_error(self, id: int, entidad: str) -> T:
        obj = self.obtener(id)
        if obj is None:
            raise RecursoNoEncontradoError(f"{entidad} {id} no encontrado.")
        return obj

    def listar(self, filtro: Callable[[T], bool] | None = None) -> list[T]:
        with self.lock:
            objetos = [self._deserializar(d) for d in self._datos.values()]
        return [o for o in objetos if filtro is None or filtro(o)]

    def buscar_uno(self, filtro: Callable[[T], bool]) -> T | None:
        return next(iter(self.listar(filtro)), None)

    def eliminar(self, id: int) -> None:
        with self.lock:
            if self._datos.pop(int(id), None) is not None:
                self._volcar()

    def __len__(self) -> int:
        return len(self._datos)

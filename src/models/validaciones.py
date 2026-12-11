"""
Funciones de validación reutilizadas por varias clases del dominio.
"""
import re

from .excepciones import DatosInvalidosError

_REGEX_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_REGEX_DNI = re.compile(r"^(\d{8})([A-Z])$")
_REGEX_NIE = re.compile(r"^([XYZ])(\d{7})([A-Z])$")
_REGEX_MATRICULA = re.compile(r"^\d{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$")
_REGEX_TELEFONO = re.compile(r"^\+?\d{9,15}$")
_LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"


def texto_obligatorio(valor, campo: str, max_len: int = 120) -> str:
    """Comprueba que ``valor`` sea un texto no vacío y lo devuelve limpio."""
    if not isinstance(valor, str) or not valor.strip():
        raise DatosInvalidosError(f"El campo '{campo}' es obligatorio.")
    valor = valor.strip()
    if len(valor) > max_len:
        raise DatosInvalidosError(f"El campo '{campo}' supera {max_len} caracteres.")
    return valor


def validar_email(email) -> str:
    email = texto_obligatorio(email, "email").lower()
    if not _REGEX_EMAIL.match(email):
        raise DatosInvalidosError("El email no tiene un formato válido.")
    return email


def validar_dni(dni) -> str:
    """Valida un DNI o NIE español, incluida la letra de control."""
    dni = texto_obligatorio(dni, "dni").upper().replace("-", "").replace(" ", "")
    m = _REGEX_DNI.match(dni)
    if m:
        numero, letra = int(m.group(1)), m.group(2)
    else:
        m = _REGEX_NIE.match(dni)
        if not m:
            raise DatosInvalidosError("El DNI/NIE no tiene un formato válido (ej. 12345678Z).")
        prefijo = {"X": "0", "Y": "1", "Z": "2"}[m.group(1)]
        numero, letra = int(prefijo + m.group(2)), m.group(3)
    if _LETRAS_DNI[numero % 23] != letra:
        raise DatosInvalidosError("La letra del DNI/NIE no es correcta.")
    return dni


def validar_telefono(telefono) -> str:
    telefono = texto_obligatorio(telefono, "telefono").replace(" ", "")
    if not _REGEX_TELEFONO.match(telefono):
        raise DatosInvalidosError("El teléfono debe tener entre 9 y 15 dígitos.")
    return telefono


def validar_matricula(matricula) -> str:
    """Matrícula española actual: 4 números + 3 consonantes (ej. 1234BCD)."""
    matricula = texto_obligatorio(matricula, "matricula").upper()
    matricula = matricula.replace(" ", "").replace("-", "")
    if not _REGEX_MATRICULA.match(matricula):
        raise DatosInvalidosError("La matrícula debe tener el formato 1234BCD.")
    return matricula


def validar_precio(precio, campo: str = "precioDia") -> float:
    try:
        precio = float(precio)
    except (TypeError, ValueError):
        raise DatosInvalidosError(f"El campo '{campo}' debe ser un número.") from None
    if precio <= 0:
        raise DatosInvalidosError(f"El campo '{campo}' debe ser mayor que 0.")
    return round(precio, 2)


def validar_password(password) -> str:
    """Política mínima: 8 caracteres, al menos una letra y un número."""
    if not isinstance(password, str) or len(password) < 8:
        raise DatosInvalidosError("La contraseña debe tener al menos 8 caracteres.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise DatosInvalidosError("La contraseña debe contener letras y números.")
    return password


def euros(importe: float) -> str:
    """Formato español para los mensajes: 5600 -> «5.600,00 €»."""
    texto = f"{importe:,.2f}"                     # 5,600.00 (formato inglés)
    return texto.replace(",", "X").replace(".", ",").replace("X", ".") + " €"

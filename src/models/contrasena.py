"""
Cifrado de contraseñas (RNF01) usando solo la librería estándar de Python.

Se usa *scrypt*: una función de hash lenta a propósito y con «sal»
(salt) aleatoria, de modo que:
  * la contraseña nunca se guarda en claro,
  * dos usuarios con la misma contraseña tienen hashes distintos,
  * probar millones de contraseñas por fuerza bruta es muy costoso.

Formato guardado:  scrypt$<n>$<r>$<p>$<sal_hex>$<hash_hex>
"""
import hashlib
import hmac
import secrets

_N, _R, _P, _LONGITUD = 2 ** 14, 8, 1, 32


def cifrar(password: str) -> str:
    """Devuelve el hash (con su sal) de ``password``."""
    sal = secrets.token_bytes(16)
    hash_ = hashlib.scrypt(password.encode("utf-8"), salt=sal, n=_N, r=_R, p=_P,
                           dklen=_LONGITUD)
    return f"scrypt${_N}${_R}${_P}${sal.hex()}${hash_.hex()}"


def verificar(password: str, guardado: str) -> bool:
    """Comprueba si ``password`` corresponde al hash ``guardado``."""
    try:
        algoritmo, n, r, p, sal_hex, hash_hex = guardado.split("$")
        if algoritmo != "scrypt":
            return False
        calculado = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(sal_hex),
                                   n=int(n), r=int(r), p=int(p), dklen=len(hash_hex) // 2)
    except (ValueError, AttributeError):
        return False
    # compare_digest: comparación en tiempo constante (evita timing attacks)
    return hmac.compare_digest(calculado.hex(), hash_hex)


#: Hash «señuelo»: cuando el email no existe se verifica contra este hash para
#: tardar lo mismo que con un email real y no revelar qué emails están registrados.
HASH_SENUELO = cifrar("senuelo-para-igualar-tiempos")

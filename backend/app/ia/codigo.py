"""Comprobaciones deterministas sobre el código Python que escriben el alumno y la IA.

Lo que se puede comprobar con código no se le pregunta a un modelo: si un código compila
lo dice `ast`, no la IA.
"""

from __future__ import annotations

import ast
import difflib
import re

_BLOQUE = re.compile(r"```(?:python|py)?[^\n]*\n(.*?)```", re.S | re.I)
_LINEA_DE_CODIGO = re.compile(
    r"^\s*(def |class |for |while |if |elif |else\s*:|try\s*:|except\b|return\b|import |from \w+ import"
    r"|print\(|input\(|#|[\w.\[\]'\"]+\s*[+\-*/%]?=(?!=))")


def bloques(texto: str) -> list[str]:
    """Bloques ``` de un texto."""
    return [b for b in _BLOQUE.findall(texto) if b.strip()]


def codigo_de(texto: str) -> str | None:
    """El código de una respuesta: sus bloques ```, o el texto entero si la mayoría de sus
    líneas son código. None si es una respuesta en prosa."""
    if encontrados := bloques(texto):
        return "\n".join(encontrados)
    lineas = [linea for linea in texto.splitlines() if linea.strip()]
    es_codigo = [bool(_LINEA_DE_CODIGO.match(linea)) for linea in lineas]
    if not lineas or sum(es_codigo) / len(lineas) < 0.5:
        return None
    # Sin ```: la prosa de antes y de después («Ejemplo:», «Así funciona») no es código.
    inicio = es_codigo.index(True)
    fin = len(es_codigo) - es_codigo[::-1].index(True)
    while fin < len(lineas) and lineas[fin][:1].isspace():  # cuerpo sangrado de la última línea
        fin += 1
    return "\n".join(lineas[inicio:fin])


def error_de_sintaxis(codigo: str) -> str | None:
    """'línea N: motivo' si el código no compila; None si compila."""
    try:
        ast.parse(codigo)
    except SyntaxError as e:
        return f"línea {e.lineno}: {e.msg}"
    except ValueError as e:
        return str(e)
    return None


def _normalizar_codigo(codigo: str) -> str:
    sin_comentarios = re.sub(r"#.*", "", codigo)
    return re.sub(r"\s+", " ", sin_comentarios.replace('"', "'")).strip().lower()


def parecido(a: str, b: str) -> float:
    """0..1: cuánto se parecen dos códigos (sin espacios, comentarios ni tipo de comillas)."""
    a, b = _normalizar_codigo(a), _normalizar_codigo(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()

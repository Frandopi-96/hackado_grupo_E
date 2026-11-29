"""Formulario inicial (HU1) definido en datos/formulario.json: las 5 preguntas del SPEC
(nivel, intereses, objetivo, disponibilidad y si viene por su empresa), con los mismos ids
que el perfil del backend (/api/perfil).

Reglas que garantiza este módulo:
- Solo se aceptan respuestas CERRADAS que existan en el fichero: nada de texto libre,
  así que ningún dato personal puede colarse hacia la IA por el formulario.
- Las preguntas `solo_codigo` (disponibilidad y empresa) no se envían a la IA: el SPEC (§6)
  dice que el Selector recibe solo nivel, intereses y objetivo.
- Acepta los valores tal como los guarda el perfil: `disponibilidad_min` como número
  (30) y `por_empresa` como booleano (true).
"""

from __future__ import annotations

import json
from functools import lru_cache

from . import config

Respuestas = dict[str, str | list[str]]


class RespuestaInvalida(ValueError):
    pass


@lru_cache
def definicion() -> dict:
    return json.loads((config.DIR_DATOS / "formulario.json").read_text(encoding="utf-8"))


def _preguntas() -> dict[str, dict]:
    return {p["id"]: p for p in definicion()["preguntas"]}


def _normalizar(valor):
    """El perfil guarda la disponibilidad como número y la empresa como booleano."""
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, list):
        return [_normalizar(v) for v in valor]
    return valor


def validar(respuestas: dict) -> Respuestas:
    """Devuelve las respuestas normalizadas (las múltiples, como lista ordenada) o lanza RespuestaInvalida."""
    preguntas = _preguntas()
    limpias: Respuestas = {}
    for pid, valor in respuestas.items():
        valor = _normalizar(valor)
        p = preguntas.get(pid)
        if p is None:
            raise RespuestaInvalida(f"pregunta desconocida: {pid}")
        validas = {o["id"] for o in p["opciones"]}
        if p["tipo"] == "multiple":
            lista = [valor] if isinstance(valor, str) else list(valor)
            if extra := [v for v in lista if v not in validas]:
                raise RespuestaInvalida(f"{pid}: opciones no válidas {extra}")
            if "max" in p and len(lista) > p["max"]:
                raise RespuestaInvalida(f"{pid}: como mucho {p['max']} opciones")
            limpias[pid] = sorted(set(lista))
        else:
            if not isinstance(valor, str) or valor not in validas:
                raise RespuestaInvalida(f"{pid}: opción no válida {valor!r}")
            limpias[pid] = valor
    if faltan := [p["id"] for p in preguntas.values() if p.get("obligatoria") and p["id"] not in limpias]:
        raise RespuestaInvalida(f"faltan respuestas obligatorias: {faltan}")
    return limpias


def para_ia(respuestas: Respuestas) -> list[dict]:
    """Pregunta y opción elegida en lenguaje natural (lo que entiende mejor un modelo)."""
    salida = []
    for p in definicion()["preguntas"]:
        if p.get("solo_codigo") or p["id"] not in respuestas:
            continue
        textos = {o["id"]: o["texto"] for o in p["opciones"]}
        valor = respuestas[p["id"]]
        elegidas = [textos[v] for v in valor] if isinstance(valor, list) else textos[valor]
        salida.append({"pregunta": p["texto"], "respuesta": elegidas})
    return salida


def minutos_dia(respuestas: Respuestas) -> int:
    return int(respuestas.get("disponibilidad_min", "30"))

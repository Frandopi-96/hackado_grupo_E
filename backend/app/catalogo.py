"""Lectura validada del catálogo local de cursos acordado en SPEC.md."""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import TypeAdapter

from .esquemas import CursoCatalogo


@lru_cache(maxsize=1)
def cursos_catalogo() -> tuple[CursoCatalogo, ...]:
    ruta = Path(__file__).with_name("catalogo.json")
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    cursos = TypeAdapter(list[CursoCatalogo]).validate_python(contenido["cursos"])
    ids = [curso.id for curso in cursos]
    if not cursos or len(ids) != len(set(ids)):
        raise ValueError("El catálogo debe incluir cursos con ID único")
    for curso in cursos:
        modulos = [modulo.id for modulo in curso.modulos]
        if len(modulos) != len(set(modulos)):
            raise ValueError("Los módulos de cada curso deben tener ID único")
    return tuple(cursos)


def buscar_curso(curso_id: str) -> CursoCatalogo | None:
    return next((curso for curso in cursos_catalogo() if curso.id == curso_id), None)

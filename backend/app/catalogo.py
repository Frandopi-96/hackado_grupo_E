"""Cursos y módulos para HU2, leídos del catálogo del proyecto (datos/catalogo.json).

Es el mismo catálogo que usan la IA, el test previo (HU4) y GET /api/catalogo: un solo
sitio para el contenido. Aquí solo se toman el curso y sus módulos.
"""

from pydantic import TypeAdapter

from .esquemas import CursoCatalogo
from .ia import catalogo as catalogo_ia


def cursos_catalogo() -> tuple[CursoCatalogo, ...]:
    cursos = [{"id": c["id"], "titulo": c["titulo"], "descripcion": c.get("descripcion", ""),
               "modulos": [{"id": m["id"], "titulo": m["titulo"]} for m in c["modulos"]]}
              for c in catalogo_ia.cursos()]
    return tuple(TypeAdapter(list[CursoCatalogo]).validate_python(cursos))


def buscar_curso(curso_id: str) -> CursoCatalogo | None:
    return next((curso for curso in cursos_catalogo() if curso.id == curso_id), None)

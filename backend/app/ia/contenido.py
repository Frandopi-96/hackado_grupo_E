"""Contenido didáctico escrito a mano por el creador del curso (no lo genera la IA).

Un fichero por vídeo, datos/contenido/<video_id>.json:

    {
      "video_id": "v05",
      "autor": "quién lo ha escrito",
      "preguntas": {"v05-f1": {"enunciado": "...", "opciones": ["...", "..."], "correcta": 0, "explicacion": "..."}},
      "test_previo": [ preguntas con el mismo formato ],
      "tarjetas": [{"concepto": "...", "explicacion": "...", "pregunta": "...", "respuesta": "..."}],
      "mini_reto": {"enunciado": "...", "criterios": ["...", "..."], "solucion_referencia": "..."},
      "faq": {"v05-f1": [{"pregunta": "...", "respuesta": "..."}]}
    }

Las claves de "preguntas" son los ids de fragmento que propone el Recortador (v05-f1, v05-f2...):
la IA decide DÓNDE se pausa el vídeo; el creador decide QUÉ se pregunta. scripts/procesar_catalogo.py
lo valida y lo une al catálogo; si un id no existe (p. ej. tras volver a recortar), avisa.

"faq" (opcional): preguntas frecuentes de cada fragmento. El Analizador propone
borradores a partir de las dudas reales; solo entran aquí si el creador las aprueba. El
Profesor las usa como contexto y la PWA puede enseñarlas antes de abrir el Profesor.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class Pregunta(BaseModel):
    enunciado: str = Field(min_length=5)
    opciones: list[str] = Field(min_length=2, max_length=4)
    correcta: int = Field(ge=0)
    explicacion: str = ""

    @model_validator(mode="after")
    def _coherente(self):
        if self.correcta >= len(self.opciones):
            raise ValueError("'correcta' apunta a una opción que no existe")
        if len({o.strip().lower() for o in self.opciones}) != len(self.opciones):
            raise ValueError("hay opciones repetidas")
        return self


class Tarjeta(BaseModel):
    concepto: str
    explicacion: str = Field(max_length=300)
    pregunta: str
    respuesta: str


class MiniReto(BaseModel):
    enunciado: str = Field(min_length=10)
    criterios: list[str] = Field(min_length=2, max_length=4)   # cada uno comprobable leyendo la respuesta
    solucion_referencia: str                                   # nunca llega al móvil (ver /api/catalogo)


class FAQ(BaseModel):
    pregunta: str = Field(min_length=5, max_length=200)
    respuesta: str = Field(min_length=5, max_length=600)


class ContenidoVideo(BaseModel):
    video_id: str
    autor: str
    preguntas: dict[str, Pregunta] = Field(default_factory=dict)
    test_previo: list[Pregunta] = Field(default_factory=list, max_length=5)
    tarjetas: list[Tarjeta] = Field(default_factory=list, max_length=8)
    mini_reto: MiniReto | None = None
    faq: dict[str, list[FAQ]] = Field(default_factory=dict)


def unir(video: dict, contenido: ContenidoVideo | None) -> tuple[dict, list[str]]:
    """Añade el contenido del creador a un vídeo del catálogo. Devuelve (vídeo, avisos)."""
    if contenido is None:
        return video, [f"{video['id']}: sin contenido del creador (datos/contenido/{video['id']}.json)"]
    avisos = []
    ids = {f["id"] for f in video.get("fragmentos", [])}
    if sobran := sorted(set(contenido.preguntas) - ids):
        avisos.append(f"{video['id']}: preguntas para fragmentos que ya no existen: {sobran}")
    if faltan := sorted(ids - set(contenido.preguntas)):
        avisos.append(f"{video['id']}: fragmentos sin pregunta: {faltan}")
    if sobran_faq := sorted(set(contenido.faq) - ids):
        avisos.append(f"{video['id']}: FAQ para fragmentos que ya no existen: {sobran_faq}")
    for f in video.get("fragmentos", []):
        if p := contenido.preguntas.get(f["id"]):
            f["pregunta"] = p.model_dump()
        if faq := contenido.faq.get(f["id"]):
            f["faq"] = [q.model_dump() for q in faq]
    video["test_previo"] = [p.model_dump() for p in contenido.test_previo]
    video["tarjetas"] = [t.model_dump() for t in contenido.tarjetas]
    if contenido.mini_reto:
        video["mini_reto"] = contenido.mini_reto.model_dump()
    video["autor_contenido"] = contenido.autor
    return video, avisos

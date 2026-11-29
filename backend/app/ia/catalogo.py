"""Lectura del catálogo (datos/catalogo.json) y de las transcripciones.

Las transcripciones completas NO van en catalogo.json (que descarga el móvil y debe
pesar poco en 4G): viven en datos/transcripciones/<video_id>.json y solo las lee el
backend para dar contexto a los agentes.

Admite un curso (`{"curso": {...}, "modulos": [...]}`, el formato del prototipo) o
varios (`{"cursos": [{"id", "titulo", "modulos": [...]}, ...]}`) para producción.
"""

from __future__ import annotations

import json
from functools import lru_cache

from . import config


class NoEncontrado(KeyError):
    pass


@lru_cache
def catalogo() -> dict:
    return json.loads(config.ruta_catalogo().read_text(encoding="utf-8"))


def recargar() -> None:
    catalogo.cache_clear()
    transcripcion.cache_clear()


def cursos() -> list[dict]:
    c = catalogo()
    if "cursos" in c:
        return c["cursos"]
    return [{**c.get("curso", {"id": "curso", "titulo": "Curso"}), "modulos": c["modulos"]}]


def curso(curso_id: str | None = None) -> dict:
    todos = cursos()
    if curso_id is None:
        return todos[0]
    for c in todos:
        if c["id"] == curso_id:
            return c
    raise NoEncontrado(f"curso {curso_id}")


def videos(curso_id: str | None = None) -> list[dict]:
    """Vídeos en el orden del curso. Sin curso_id: los de todos los cursos."""
    elegidos = cursos() if curso_id is None else [curso(curso_id)]
    return [v | {"modulo_id": m["id"], "modulo_titulo": m["titulo"], "curso_id": c["id"]}
            for c in elegidos for m in c["modulos"] for v in m["videos"]]


def video(video_id: str) -> dict:
    for v in videos():
        if v["id"] == video_id:
            return v
    raise NoEncontrado(f"vídeo {video_id}")


def fragmento(video_id: str, fragmento_id: str | None = None, segundo: float | None = None) -> dict:
    """Busca un fragmento por id o por el segundo de reproducción."""
    v = video(video_id)
    frags = v.get("fragmentos", [])
    if not frags:
        # Vídeo aún sin procesar por el Recortador: ventana de 4 minutos alrededor del
        # segundo actual. Así el Profesor funciona en todo el catálogo desde el primer día.
        centro = segundo if segundo is not None else 0
        inicio = max(0, int(centro) - 180)
        return {"id": f"{video_id}-t{inicio}", "titulo": v["titulo"], "inicio_s": inicio,
                "fin_s": inicio + 240, "resumen": v.get("descripcion", ""), "provisional": True}
    if fragmento_id:
        for f in frags:
            if f["id"] == fragmento_id:
                return f
        raise NoEncontrado(f"fragmento {fragmento_id}")
    if segundo is not None:
        for f in frags:
            if f["inicio_s"] <= segundo < f["fin_s"]:
                return f
        return frags[-1]
    return frags[0]


@lru_cache
def transcripcion(video_id: str) -> dict | None:
    ruta = config.DIR_DATOS / "transcripciones" / f"{video_id}.json"
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def texto_entre(video_id: str, inicio_s: float, fin_s: float, max_caracteres: int = 6000) -> str:
    """Texto que se dice en el vídeo entre dos instantes (para dar contexto al Profesor)."""
    t = transcripcion(video_id)
    if not t:
        return ""
    partes = [s["texto"] for s in t["segmentos"] if s["fin"] > inicio_s and s["inicio"] < fin_s]
    texto = " ".join(partes)
    if len(texto) > max_caracteres:
        texto = texto[:max_caracteres].rsplit(" ", 1)[0] + "…"
    return texto


def _resumen_video(v: dict, max_caracteres: int = 400) -> str:
    # El resumen del Recortador si existe; si no, la descripción del catálogo de 480 Academy.
    texto = v.get("resumen") or v.get("descripcion") or ""
    if v.get("conceptos"):
        texto += f" Conceptos: {', '.join(v['conceptos'][:8])}."
    texto = texto.strip() or "(sin resumen todavía)"
    return texto if len(texto) <= max_caracteres else texto[:max_caracteres].rsplit(" ", 1)[0] + "…"


def contexto_hasta(video_id: str, fragmento_id: str) -> dict:
    """Lo que el alumno YA ha visto del curso hasta este fragmento, y lo que queda por ver.

    - visto: resumen de cada vídeo anterior + fragmentos anteriores del vídeo actual.
    - actual: el fragmento en curso.
    - pendiente: SOLO títulos de lo que viene después (para poder decir "eso se ve en X"
      sin adelantar el contenido).
    Escala con el tamaño del curso: un resumen corto por vídeo, no transcripciones.
    """
    actual_v = video(video_id)
    lista = videos(actual_v["curso_id"])
    pos = next(i for i, v in enumerate(lista) if v["id"] == video_id)
    frags = actual_v.get("fragmentos", [])
    pos_f = next((i for i, f in enumerate(frags) if f["id"] == fragmento_id), 0)

    visto = [f"- M{v['modulo_id']} «{v['titulo']}»: {_resumen_video(v)}" for v in lista[:pos]]
    visto += [f"- «{actual_v['titulo']}», fragmento «{f['titulo']}»: {f.get('resumen', '')}" for f in frags[:pos_f]]
    pendiente = [f"«{f['titulo']}» (más adelante en este vídeo)" for f in frags[pos_f + 1:]]
    pendiente += [f"M{v['modulo_id']} «{v['titulo']}»" for v in lista[pos + 1:]]
    return {"curso": curso(actual_v["curso_id"])["titulo"], "visto": visto, "pendiente": pendiente}


def mapa_curso(curso_id: str | None = None) -> list[dict]:
    """Los vídeos DE ESE CURSO, con su resumen, para el Selector (sin transcripciones ni preguntas)."""
    c = curso(curso_id)
    return [
        {
            "modulo_id": m["id"],
            "modulo": m["titulo"],
            "videos": [
                {
                    "video_id": v["id"],
                    "titulo": v["titulo"],
                    "minutos": round(v.get("duracion_s", 0) / 60),
                    "nivel": v.get("nivel", "basico"),
                    "resumen": _resumen_video(v, 300),
                }
                for v in m["videos"]
            ],
        }
        for m in c["modulos"]
    ]

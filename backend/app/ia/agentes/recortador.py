"""Agente Recortador (offline, una vez por vídeo). Instrucciones: agentes/recortador.md

Transcripción con marcas de tiempo -> fragmentos (dónde se pausa el vídeo para preguntar),
con título y resumen, más el resumen, los conceptos y el nivel del vídeo.

Las preguntas, el test previo, las tarjetas y el mini reto NO los genera la IA: los escribe
el creador del curso en datos/contenido/<video>.json (ver app/ia/contenido.py).

La IA propone; el código comprueba: los fragmentos cubren el vídeo sin huecos ni solapes y
duran entre 1 y 8 minutos. Si algo falla, se le devuelve el error al modelo para que lo
corrija (ver cliente.completar_json). Después, una persona del equipo lo revisa.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field

from .. import cliente
from ..prompts import cargar


class Fragmento(BaseModel):
    titulo: str
    inicio_s: float = Field(ge=0)
    fin_s: float = Field(gt=0)
    resumen: str


class SalidaRecortador(BaseModel):
    resumen: str
    conceptos: list[str] = Field(min_length=2, max_length=10)
    nivel: Literal["basico", "intermedio", "avanzado"]
    fragmentos: list[Fragmento] = Field(min_length=2, max_length=10)


def _mmss(segundos: float) -> str:
    return f"{int(segundos // 60):02d}:{int(segundos % 60):02d}"


def _transcripcion_compacta(segmentos: list[dict]) -> str:
    return "\n".join(f"[{_mmss(s['inicio'])}] {s['texto']}" for s in segmentos)


def validar(salida: SalidaRecortador, duracion_s: float) -> list[str]:
    """Errores que el código NO puede arreglar solo. Los cortes se comprueban tal y como
    quedarán tras _normalizar (empezar en 0, sin huecos, acabar al final del vídeo): pequeños
    desajustes del modelo con los segundos no merecen un reintento."""
    errores = []
    frags = salida.fragmentos
    cortes = [0.0] + [f.fin_s for f in frags[:-1]] + [duracion_s]
    for i in range(len(frags)):
        dur = cortes[i + 1] - cortes[i]
        if dur <= 0:
            errores.append(f"el fragmento {i + 1} termina antes de empezar: los fin_s deben ir en aumento")
        elif dur < 60 or dur > 480:
            errores.append(f"el fragmento {i + 1} dura {dur:.0f} s; debe durar entre 120 y 360 s "
                           f"(el vídeo dura {duracion_s:.0f} s en total)")
    errores += cliente.textos_cortados(salida.model_dump())
    return errores


def _normalizar(salida: SalidaRecortador, video_id: str, duracion_s: float) -> dict:
    """Ajusta los cortes para que encajen exactamente y añade ids estables."""
    datos = salida.model_dump()
    frags = datos["fragmentos"]
    frags[0]["inicio_s"] = 0
    for i in range(1, len(frags)):
        frags[i]["inicio_s"] = frags[i - 1]["fin_s"]
    frags[-1]["fin_s"] = duracion_s
    for i, f in enumerate(frags, 1):
        f["id"] = f"{video_id}-f{i}"
        f["inicio_s"], f["fin_s"] = round(f["inicio_s"]), round(f["fin_s"])
    return datos


async def recortar(video_id: str, titulo: str, transcripcion: dict) -> tuple[dict, dict]:
    ficha = cargar("recortador")
    duracion = transcripcion["duracion_s"]
    mensaje = (
        f"VÍDEO: {titulo}\nDURACIÓN: {duracion:.0f} segundos ({_mmss(duracion)})\n"
        f"ORIGEN DE LA TRANSCRIPCIÓN: {transcripcion['origen']}\n\n"
        f"TRANSCRIPCIÓN:\n{_transcripcion_compacta(transcripcion['segmentos'])}"
    )
    salida, respuestas = await cliente.completar_json(
        ficha,
        [{"role": "user", "content": mensaje}],
        SalidaRecortador,
        simulador=lambda _m: _simular(titulo, transcripcion),
        validar=lambda s: validar(s, duracion),
    )
    return _normalizar(salida, video_id, duracion), cliente.metricas(respuestas)


def _simular(titulo: str, transcripcion: dict) -> str:
    """Contenido de relleno con la estructura correcta, para trabajar sin API key.
    Está marcado como [SIMULADO] para que nadie lo confunda con contenido real."""
    duracion = transcripcion["duracion_s"]
    n = max(2, min(6, round(duracion / 240)))
    paso = duracion / n
    segs = transcripcion["segmentos"]

    def texto(a, b):
        completo = " ".join(s["texto"] for s in segs if a <= s["inicio"] < b)
        return completo if len(completo) <= 140 else completo[:140].rsplit(" ", 1)[0] + "..."

    frags = [{"titulo": f"[SIMULADO] {titulo} · parte {i + 1}", "inicio_s": i * paso,
              "fin_s": (i + 1) * paso, "resumen": texto(i * paso, (i + 1) * paso)} for i in range(n)]
    return json.dumps({
        "resumen": f"[SIMULADO] Resumen de «{titulo}».",
        "conceptos": [titulo.lower(), "python"],
        "nivel": "basico",
        "fragmentos": frags,
    }, ensure_ascii=False)

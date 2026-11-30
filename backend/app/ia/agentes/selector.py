"""Agente Selector de cursos (HU2). Instrucciones: agentes/selector.md

Reparto de trabajo entre IA y código:
- El código valida las respuestas del formulario (las 5 preguntas cerradas del SPEC, en
  datos/formulario.json) y solo pasa a la IA nivel, intereses y objetivo (SPEC §6).
- La IA ve SOLO los vídeos del curso elegido, cada uno con su resumen, y decide: si cada
  MÓDULO es recomendado u opcional para este perfil (con su motivo) y las excepciones
  (vídeos opcionales sueltos con su motivo). Un módulo opcional hace opcionales sus vídeos;
  su reto sigue siendo obligatorio (evaluacion.py). Así la salida crece con
  el número de módulos, no con el de vídeos: escala a cursos grandes.
- El código valida la salida, aplica las reglas fijas (quien nunca ha programado no se
  salta nada; nunca todo opcional), reparte las sesiones por día (aritmética) y guarda las
  decisiones en caché: perfiles iguales no se vuelven a pagar.
- Si la IA falla, hay un itinerario por reglas: todo recomendado (ante la duda, recomendado;
  el alumno puede saltar lo que ya sepa con el test previo de la HU4).
"""

from __future__ import annotations

from typing import Literal

import hashlib
import json
import logging

from pydantic import BaseModel, Field

from .. import almacen, catalogo, cliente, formulario
from ..prompts import cargar

log = logging.getLogger(__name__)


class PeticionItinerario(BaseModel):
    """Respuestas del formulario inicial. Sin datos personales: solo ids de opciones cerradas."""
    curso_id: str | None = None
    respuestas: dict[str, bool | int | str | list[str]]   # como las guarda /api/perfil


class MotivoModulo(BaseModel):
    modulo_id: int
    motivo: str = Field(max_length=200)
    estado: Literal["recomendado", "opcional"] = "recomendado"   # lo decide la IA según el perfil


class Opcional(BaseModel):
    video_id: str
    motivo: str = Field(max_length=200)


class SalidaSelector(BaseModel):
    mensaje: str = Field(max_length=400)
    modulos: list[MotivoModulo]
    opcionales: list[Opcional] = Field(default_factory=list)


def _sin_solo_codigo(respuestas: dict) -> dict:
    solo_codigo = {p["id"] for p in formulario.definicion()["preguntas"] if p.get("solo_codigo")}
    return {k: v for k, v in respuestas.items() if k not in solo_codigo}


def clave_cache(curso_id: str, respuestas: dict) -> str:
    """Cambia si cambia el curso o el prompt/modelo del Selector: nunca se sirve un plan viejo."""
    version = hashlib.sha1(json.dumps(catalogo.mapa_curso(curso_id)).encode()).hexdigest()[:8]
    return f"itinerario:{curso_id}:{version}:{cargar('selector').version}:" + hashlib.sha1(
        json.dumps(_sin_solo_codigo(respuestas), sort_keys=True).encode()).hexdigest()


def _validar(salida: SalidaSelector, mapa: list[dict]) -> list[str]:
    errores = []
    modulos = {m["modulo_id"] for m in mapa}
    videos = {v["video_id"] for m in mapa for v in m["videos"]}
    recibidos = [m.modulo_id for m in salida.modulos]
    if faltan := sorted(modulos - set(recibidos)):
        errores.append(f"falta el motivo de estos modulo_id: {faltan}")
    if sobran := sorted(set(recibidos) - modulos):
        errores.append(f"estos modulo_id no existen: {sobran}")
    if inventados := [o.video_id for o in salida.opcionales if o.video_id not in videos]:
        errores.append(f"estos video_id no existen en el curso: {inventados}")
    if len({o.video_id for o in salida.opcionales}) >= len(videos):
        errores.append("no puede ser todo opcional: al menos un vídeo debe ser recomendado")
    if salida.modulos and all(m.estado == "opcional" for m in salida.modulos):
        errores.append("no puede ser todo opcional: al menos un módulo debe ser recomendado")
    return errores


def videos_opcionales(salida: SalidaSelector, mapa: list[dict]) -> set[str]:
    """Vídeos opcionales del plan: los sueltos y todos los de los módulos opcionales."""
    modulos = {m.modulo_id for m in salida.modulos if m.estado == "opcional"}
    return {o.video_id for o in salida.opcionales} | {
        v["video_id"] for m in mapa if m["modulo_id"] in modulos for v in m["videos"]}


def _solo_recomendado(salida: SalidaSelector) -> SalidaSelector:
    """Regla de código: quien nunca ha programado no se salta nada, diga lo que diga el modelo."""
    return salida.model_copy(update={
        "opcionales": [], "modulos": [m.model_copy(update={"estado": "recomendado"}) for m in salida.modulos]})


def repartir_sesiones(videos: list[dict], minutos_dia: int) -> list[dict]:
    """Reparte los vídeos recomendados, en orden, en días de como mucho `minutos_dia`
    (un vídeo más largo que el día ocupa un día él solo). Cuenta +20 % por las preguntas."""
    sesiones, actual, usados = [], [], 0
    for v in videos:
        if v["estado"] != "recomendado":
            continue
        coste = round(v["minutos"] * 1.2)
        if actual and usados + coste > minutos_dia:
            sesiones.append({"dia": len(sesiones) + 1, "video_ids": actual, "minutos": usados})
            actual, usados = [], 0
        actual.append(v["video_id"])
        usados += coste
    if actual:
        sesiones.append({"dia": len(sesiones) + 1, "video_ids": actual, "minutos": usados})
    return sesiones


def _montar(mapa: list[dict], salida: SalidaSelector, minutos: int, origen: str, curso_id: str) -> dict:
    motivos_mod = {m.modulo_id: m.motivo for m in salida.modulos}
    modulo_opcional = {m.modulo_id for m in salida.modulos if m.estado == "opcional"}
    opcionales = {o.video_id: o.motivo for o in salida.opcionales}
    modulos, plano = [], []
    for m in mapa:
        en_opcional = m["modulo_id"] in modulo_opcional
        vids = [{"video_id": v["video_id"], "titulo": v["titulo"], "minutos": v["minutos"],
                 "estado": "opcional" if en_opcional or v["video_id"] in opcionales else "recomendado",
                 "motivo": opcionales.get(v["video_id"], motivos_mod.get(m["modulo_id"], ""))}
                for v in m["videos"]]
        plano += vids
        opcional = en_opcional or not any(v["estado"] == "recomendado" for v in vids)
        modulos.append({"modulo_id": m["modulo_id"], "titulo": m["modulo"],
                        "estado": "opcional" if opcional else "recomendado",
                        "motivo": motivos_mod.get(m["modulo_id"], ""), "videos": vids})
    return {"curso_id": curso_id, "mensaje": salida.mensaje, "modulos": modulos,
            "sesiones": repartir_sesiones(plano, minutos), "origen": origen}


def por_reglas(respuestas: dict, mapa: list[dict]) -> SalidaSelector:
    """Plan B sin IA: todo recomendado. Con 5 preguntas no hay base para decidir qué sabe ya
    el alumno; lo que domine lo salta con el test previo de cada vídeo (HU4)."""
    return SalidaSelector(
        mensaje="Este es tu itinerario completo. Si ya sabes lo que explica un vídeo, haz su test previo y sáltalo.",
        modulos=[MotivoModulo(modulo_id=m["modulo_id"], motivo="Forma parte de la base del curso.") for m in mapa],
        opcionales=[])


def _simular(respuestas: dict, mapa: list[dict]) -> str:
    """Modo sin IA, parecido a lo que haría el modelo: quien ya programa en otro lenguaje puede
    saltarse el primer módulo entero; quien ha programado algo, sus dos primeros vídeos."""
    salida = por_reglas(respuestas, mapa)
    primeros = [v["video_id"] for v in mapa[0]["videos"]]
    if respuestas.get("nivel") == "otro_lenguaje" and len(mapa) > 1:
        salida.modulos[0] = MotivoModulo(modulo_id=mapa[0]["modulo_id"], estado="opcional",
                                         motivo="[SIMULADO] Ya programas en otro lenguaje: demuéstralo con el reto del módulo.")
    elif respuestas.get("nivel") == "algo":
        salida.opcionales = [Opcional(video_id=v, motivo="[SIMULADO] Seguramente ya lo has visto: puedes saltarlo.")
                             for v in primeros[:2]]
    salida.mensaje = "[SIMULADO] " + salida.mensaje
    return salida.model_dump_json()


async def generar(p: PeticionItinerario) -> tuple[dict, dict]:
    respuestas = formulario.validar(p.respuestas)
    curso = catalogo.curso(p.curso_id)
    mapa = catalogo.mapa_curso(curso["id"])
    minutos = formulario.minutos_dia(respuestas)

    clave = clave_cache(curso["id"], respuestas)
    if guardado := almacen.leer_cache(clave):
        return _montar(mapa, SalidaSelector.model_validate(guardado), minutos, "cache", curso["id"]), \
            {"llamadas": 0, "coste_eur": 0.0}

    mensaje = (
        "RESPUESTAS DEL FORMULARIO:\n" + json.dumps(formulario.para_ia(respuestas), ensure_ascii=False, indent=1)
        + f"\n\nCURSO: {curso['titulo']}\nVÍDEOS DEL CURSO (por módulos, con su resumen):\n"
        + json.dumps(mapa, ensure_ascii=False)
    )
    try:
        salida, respuestas_ia = await cliente.completar_json(
            cargar("selector"),
            [{"role": "user", "content": mensaje}],
            SalidaSelector,
            simulador=lambda _m: _simular(respuestas, mapa),
            validar=lambda s: _validar(s, mapa),
        )
    except cliente.ErrorIA as e:
        log.warning("selector: la IA ha fallado, se usa el plan B: %s", e)
        return _montar(mapa, por_reglas(respuestas, mapa), minutos, "reglas", curso["id"]), \
            {"llamadas": 0, "coste_eur": 0.0, "error": "fallback_reglas"}
    if respuestas.get("nivel") == "nunca":
        salida = _solo_recomendado(salida)

    almacen.guardar_cache(clave, salida.model_dump())  # decisiones de la IA; las sesiones se recalculan
    return _montar(mapa, salida, minutos, "ia", curso["id"]), cliente.metricas(respuestas_ia)

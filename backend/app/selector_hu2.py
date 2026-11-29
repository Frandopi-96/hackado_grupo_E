"""Itinerario de HU2 a partir del Selector de IA (app/ia/agentes/selector.py).

El Selector ya hace todo lo que pide la HU2: recibe solo las respuestas cerradas del
formulario (sin nombre, email ni id), decide qué vídeos son opcionales, reparte los
vídeos en sesiones según los minutos al día y, si la IA falla, devuelve un plan por
reglas. Sin SCW_SECRET_KEY funciona en modo simulado y no gasta nada.

Aquí solo se adapta su respuesta al contrato de /api/cursos/{id}/itinerario: cada
módulo aparece una vez, en el día en que empieza, con sus vídeos.
"""

import anyio.from_thread

from .ia.agentes import selector


def _a_sesiones(plan: dict) -> dict:
    dia_de_video = {v: s["dia"] for s in plan["sesiones"] for v in s["video_ids"]}
    inicio = {}
    for modulo in plan["modulos"]:
        dias = [dia_de_video[v["video_id"]] for v in modulo["videos"] if v["video_id"] in dia_de_video]
        inicio[modulo["modulo_id"]] = min(dias, default=1)
    # Días consecutivos desde 1 aunque un módulo largo ocupe varios días.
    numero = {dia: i for i, dia in enumerate(sorted(set(inicio.values())), start=1)}
    sesiones: dict[int, list] = {}
    for modulo in plan["modulos"]:
        sesiones.setdefault(numero[inicio[modulo["modulo_id"]]], []).append({
            "id": modulo["modulo_id"],
            "tipo": modulo["estado"],
            "motivo": modulo["motivo"] or "Forma parte del curso.",
            "videos": [{"id": v["video_id"], "titulo": v["titulo"], "tipo": v["estado"],
                        "motivo": v["motivo"]} for v in modulo["videos"]],
        })
    return {"sesiones": [{"dia": d, "modulos": m} for d, m in sorted(sesiones.items())]}


class SelectorIA:
    def generar(self, perfil: dict, curso: dict) -> dict:
        peticion = selector.PeticionItinerario(curso_id=curso["id"], respuestas=perfil)
        # El endpoint es síncrono (corre en un hilo de FastAPI): la llamada asíncrona
        # se ejecuta en el bucle principal, donde vive el cliente HTTP de la IA.
        plan, _metricas = anyio.from_thread.run(selector.generar, peticion)
        return _a_sesiones(plan)

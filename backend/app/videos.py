"""Vídeos del curso para el alumno y test previo para saltarse un vídeo (HU4).

- Las preguntas salen del catálogo (datos/catalogo.json, campo test_previo).
- La corrección se hace SIEMPRE aquí, en el servidor y con código (sin IA): el móvil
  nunca recibe la respuesta correcta antes de contestar.
- Si el alumno suspende, solo se le dice cuántas ha acertado y cuáles ha fallado,
  sin las respuestas ni las explicaciones: si no, podría repetir el test y aprobar
  sin haber visto el vídeo. Las explicaciones se devuelven al aprobar.
- Mientras el test está abierto, el Profesor IA no responde (almacen.abrir_evaluacion).
"""

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from .auth import alumno_actual
from .db import get_conn
from .ia import almacen, catalogo

router = APIRouter(prefix="/api/videos", tags=["vídeos"])

# Aciertos necesarios para dar el vídeo por completado sin verlo.
# Con 3 preguntas de 4 opciones, contestar al azar aprueba un 1,6 % de las veces con 3/3
# y un 16 % con 2/3. Para cambiarlo, basta con esta línea.
ACIERTOS_PARA_APROBAR = 3


class RespuestasTest(BaseModel):
    respuestas: list[int] = Field(min_length=1, max_length=10)


def _video(video_id: str) -> dict:
    try:
        return catalogo.video(video_id)
    except catalogo.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vídeo no encontrado")


def _completado(conn: psycopg.Connection, alumno_id, video_id: str) -> str | None:
    fila = conn.execute(
        "SELECT via FROM video_completado WHERE alumno_id = %s AND video_id = %s",
        (alumno_id, video_id),
    ).fetchone()
    return fila["via"] if fila else None


def _aprobar_necesarios(total: int) -> int:
    return min(ACIERTOS_PARA_APROBAR, total)


@router.get("/{video_id}")
def ver_video(video_id: str, alumno: dict = Depends(alumno_actual),
              conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Datos del vídeo para la pantalla previa: resumen, conceptos y si ya está completado."""
    v = _video(video_id)
    via = _completado(conn, alumno["id"], video_id)
    return {
        "id": v["id"],
        "titulo": v["titulo"],
        "resumen": v.get("resumen", ""),
        "conceptos": v.get("conceptos", []),
        "youtube_id": v.get("youtube_id"),
        "duracion_s": v.get("duracion_s"),
        "tiene_test": bool(v.get("test_previo")),
        "completado": via is not None,
        "completado_via": via,
    }


@router.post("/{video_id}/visto")
def marcar_visto(video_id: str, alumno: dict = Depends(alumno_actual),
                 conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """HU3: el alumno ha llegado al final del vídeo. Lo da por completado (vía 'video')."""
    _video(video_id)
    nuevo = conn.execute(
        """INSERT INTO video_completado (alumno_id, video_id, via) VALUES (%s, %s, 'video')
           ON CONFLICT (alumno_id, video_id) DO NOTHING RETURNING video_id""",
        (alumno["id"], video_id),
    ).fetchone()
    if nuevo:
        almacen.registrar_eventos(str(alumno["id"]), [{"tipo": "video_completado", "video_id": video_id, "valor": 1}])
    return {"completado": True}


@router.get("/{video_id}/test")
def abrir_test(video_id: str, alumno: dict = Depends(alumno_actual)) -> dict:
    """Preguntas del test previo, SIN la respuesta correcta ni la explicación.
    Abre la evaluación: hasta que se corrija, el Profesor IA no responde."""
    preguntas = _video(video_id).get("test_previo") or []
    if not preguntas:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este vídeo no tiene test previo")
    almacen.abrir_evaluacion(str(alumno["id"]), video_id)
    return {
        "preguntas": [{"enunciado": p["enunciado"], "opciones": p["opciones"]} for p in preguntas],
        "aciertos_para_aprobar": _aprobar_necesarios(len(preguntas)),
    }


@router.post("/{video_id}/test")
def corregir_test(video_id: str, datos: RespuestasTest, alumno: dict = Depends(alumno_actual),
                  conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Corrige el test con código. Si aprueba, el vídeo queda como completado."""
    preguntas = _video(video_id).get("test_previo") or []
    if not preguntas:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este vídeo no tiene test previo")
    if len(datos.respuestas) != len(preguntas):
        raise HTTPException(422, "Hay que responder todas las preguntas")
    for r, p in zip(datos.respuestas, preguntas):
        if not 0 <= r < len(p["opciones"]):
            raise HTTPException(422, "Respuesta no válida")

    acertadas = [r == p["correcta"] for r, p in zip(datos.respuestas, preguntas)]
    aciertos = sum(acertadas)
    necesarios = _aprobar_necesarios(len(preguntas))
    aprobado = aciertos >= necesarios
    alumno_id = str(alumno["id"])

    if aprobado:
        conn.execute(
            """INSERT INTO video_completado (alumno_id, video_id, via) VALUES (%s, %s, 'test')
               ON CONFLICT (alumno_id, video_id) DO NOTHING""",
            (alumno["id"], video_id),
        )
    almacen.cerrar_evaluacion(alumno_id)
    # Para el Analizador de los tutores (HU8): sin texto, solo el resultado.
    eventos = [{"tipo": "test_previo", "video_id": video_id, "valor": 1 if aprobado else 0}]
    if aprobado:
        eventos.append({"tipo": "video_completado", "video_id": video_id, "valor": 1})
    almacen.registrar_eventos(alumno_id, eventos)

    resultado = {
        "aprobado": aprobado,
        "aciertos": aciertos,
        "total": len(preguntas),
        "aciertos_para_aprobar": necesarios,
        "acertadas": acertadas,
    }
    if aprobado:
        resultado["explicaciones"] = [p.get("explicacion", "") for p in preguntas]
    return resultado

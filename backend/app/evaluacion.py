"""Reto obligatorio de cada módulo y test final del curso.

- Un mini reto por módulo: el del último vídeo del módulo que tiene reto en el catálogo (lo
  escribe el creador del curso). Lo corrige el Examinador (IA) desde aquí, en el servidor, y
  si aprueba (nota >= 5) se guarda en reto_modulo. La montaña (progreso.py) no da un módulo
  por completado sin su reto aprobado, aunque sea opcional en el itinerario.
- Test final: con todos los módulos completados. Una pregunta por vídeo, al azar entre las
  de su test previo, corregida aquí con código (sin IA). Se aprueba con el 70 %. Las
  preguntas de cada intento se guardan en el servidor: el móvil nunca recibe las correctas
  antes de contestar ni puede elegir qué preguntas le tocan.
- Mientras el test final está abierto, el Profesor IA no responde (almacen.abrir_evaluacion).
- Los retos aprobados y el test final se guardan aquí y no en las tablas de la IA, que se
  purgan a los 90 días: el progreso del alumno no puede caducar.
"""

import math
import random
import threading

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .auth import alumno_actual
from .db import conectar, get_conn
from .ia import almacen, catalogo
from .ia.agentes import examinador

router = APIRouter(prefix="/api/cursos", tags=["evaluación"])

NOTA_RETO = 5            # mismo umbral que el Examinador (aprobado = nota >= 5)
PARTE_TEST_FINAL = 0.7   # 70 %: con 12 preguntas, 9 aciertos
EVALUACION_TEST_FINAL = "test-final"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS reto_modulo (
    alumno_id   UUID NOT NULL REFERENCES alumno(id) ON DELETE CASCADE,
    curso_id    TEXT NOT NULL,
    modulo_id   INTEGER NOT NULL,
    nota        DOUBLE PRECISION NOT NULL,
    aprobado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (alumno_id, curso_id, modulo_id)
);
CREATE TABLE IF NOT EXISTS test_final (
    id           BIGSERIAL PRIMARY KEY,
    alumno_id    UUID NOT NULL REFERENCES alumno(id) ON DELETE CASCADE,
    curso_id     TEXT NOT NULL,
    preguntas    JSONB NOT NULL,
    abierto_en   TIMESTAMPTZ NOT NULL DEFAULT now(),
    aciertos     INTEGER,
    aprobado     BOOLEAN,
    corregido_en TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS test_final_alumno ON test_final (alumno_id, curso_id, abierto_en);
"""

_lista = False
_cerrojo = threading.Lock()


def asegurar_tablas() -> None:
    global _lista
    if _lista:
        return
    with _cerrojo:
        if not _lista:
            with conectar() as conn:
                conn.execute(ESQUEMA)
            _lista = True


# ---------- Consultas que usa la montaña ----------

def reto_de_modulo(modulo: dict) -> dict | None:
    """El vídeo cuyo mini reto es el reto del módulo: el último con reto."""
    con_reto = [v for v in modulo.get("videos", []) if v.get("mini_reto")]
    return con_reto[-1] if con_reto else None


def retos_aprobados(conn: psycopg.Connection, alumno_id, curso_id: str) -> set[int]:
    asegurar_tablas()
    filas = conn.execute("SELECT modulo_id FROM reto_modulo WHERE alumno_id = %s AND curso_id = %s",
                         (alumno_id, curso_id)).fetchall()
    return {f["modulo_id"] for f in filas}


def test_final_aprobado(conn: psycopg.Connection, alumno_id, curso_id: str) -> bool:
    asegurar_tablas()
    return conn.execute("SELECT 1 FROM test_final WHERE alumno_id = %s AND curso_id = %s AND aprobado",
                        (alumno_id, curso_id)).fetchone() is not None


def aciertos_para_aprobar(total: int) -> int:
    return math.ceil(total * PARTE_TEST_FINAL - 1e-9)


# ---------- Reto del módulo ----------

class RespuestaReto(BaseModel):
    respuesta: str = Field(min_length=1, max_length=4000)


def _curso(curso_id: str) -> dict:
    try:
        return catalogo.curso(curso_id)
    except catalogo.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso no encontrado") from None


def _modulo(curso: dict, modulo_id: int) -> dict:
    modulo = next((m for m in curso["modulos"] if m["id"] == modulo_id), None)
    if not modulo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Módulo no encontrado")
    return modulo


@router.post("/{curso_id}/modulos/{modulo_id}/reto")
async def corregir_reto(curso_id: str, modulo_id: int, datos: RespuestaReto,
                        alumno: dict = Depends(alumno_actual),
                        conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Corrige el reto del módulo con el Examinador. Si aprueba, el módulo puede completarse."""
    from . import progreso  # aquí para no crear un import circular

    curso = _curso(curso_id)
    video = reto_de_modulo(_modulo(curso, modulo_id))
    if not video:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este módulo no tiene reto")
    correccion = await examinador.corregir(examinador.PeticionExaminador(
        alumno_id=str(alumno["id"]), nombre_alumno=alumno.get("nombre", ""),
        video_id=video["id"], respuesta=datos.respuesta))
    aprobado = bool(correccion.get("ok") and (correccion.get("nota") or 0) >= NOTA_RETO)
    if aprobado:
        asegurar_tablas()
        conn.execute(
            """INSERT INTO reto_modulo (alumno_id, curso_id, modulo_id, nota) VALUES (%s, %s, %s, %s)
               ON CONFLICT (alumno_id, curso_id, modulo_id) DO UPDATE
               SET nota = GREATEST(reto_modulo.nota, EXCLUDED.nota)""",
            (alumno["id"], curso_id, modulo_id, correccion["nota"]))
    estado = progreso.calcular_para(alumno, conn, curso)
    completado = next(m["estado"] for m in estado["modulos"] if m["id"] == modulo_id) == "completado"
    return correccion | {"aprobado": aprobado, "modulo_id": modulo_id, "modulo_completado": completado}


# ---------- Test final ----------

class RespuestasTestFinal(BaseModel):
    respuestas: list[int] = Field(min_length=1, max_length=60)


@router.get("/{curso_id}/test-final")
def abrir_test_final(curso_id: str, alumno: dict = Depends(alumno_actual),
                     conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Una pregunta por vídeo, SIN la respuesta. Bloqueado hasta completar todos los módulos."""
    from . import progreso

    curso = _curso(curso_id)
    estado = progreso.calcular_para(alumno, conn, curso)
    if not estado["test_final"]["desbloqueado"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "Completa todos los módulos para hacer el test final")
    elegidas = []
    for v in catalogo.videos(curso_id):
        opciones = v.get("test_previo") or []
        if opciones:
            i = random.randrange(len(opciones))
            elegidas.append({"video_id": v["id"], "indice": i})
    asegurar_tablas()
    conn.execute("INSERT INTO test_final (alumno_id, curso_id, preguntas) VALUES (%s, %s, %s)",
                 (alumno["id"], curso_id, Jsonb(elegidas)))
    almacen.abrir_evaluacion(str(alumno["id"]), EVALUACION_TEST_FINAL)
    preguntas = []
    for e in elegidas:
        v = catalogo.video(e["video_id"])
        p = v["test_previo"][e["indice"]]
        preguntas.append({"enunciado": p["enunciado"], "opciones": p["opciones"], "video": v["titulo"]})
    return {"preguntas": preguntas, "aciertos_para_aprobar": aciertos_para_aprobar(len(preguntas))}


@router.post("/{curso_id}/test-final")
def corregir_test_final(curso_id: str, datos: RespuestasTestFinal, alumno: dict = Depends(alumno_actual),
                        conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Corrige con código el último test final abierto. Al aprobar, el alumno llega a la cima."""
    _curso(curso_id)
    asegurar_tablas()
    intento = conn.execute(
        """SELECT id, preguntas FROM test_final WHERE alumno_id = %s AND curso_id = %s AND aprobado IS NULL
           ORDER BY abierto_en DESC LIMIT 1""", (alumno["id"], curso_id)).fetchone()
    if not intento:
        raise HTTPException(status.HTTP_409_CONFLICT, "No hay ningún test final abierto")
    preguntas = [catalogo.video(e["video_id"])["test_previo"][e["indice"]] for e in intento["preguntas"]]
    if len(datos.respuestas) != len(preguntas):
        raise HTTPException(422, "Hay que responder todas las preguntas")
    if any(not 0 <= r < len(p["opciones"]) for r, p in zip(datos.respuestas, preguntas)):
        raise HTTPException(422, "Respuesta no válida")

    acertadas = [r == p["correcta"] for r, p in zip(datos.respuestas, preguntas)]
    aciertos, necesarios = sum(acertadas), aciertos_para_aprobar(len(preguntas))
    aprobado = aciertos >= necesarios
    conn.execute("UPDATE test_final SET aciertos = %s, aprobado = %s, corregido_en = now() WHERE id = %s",
                 (aciertos, aprobado, intento["id"]))
    almacen.cerrar_evaluacion(str(alumno["id"]))
    respuesta = {"aprobado": aprobado, "aciertos": aciertos, "total": len(preguntas),
                 "aciertos_para_aprobar": necesarios, "acertadas": acertadas}
    if aprobado:  # como en el test previo: las soluciones solo al aprobar
        respuesta |= {"correctas": [p["correcta"] for p in preguntas],
                      "explicaciones": [p.get("explicacion", "") for p in preguntas]}
    return respuesta

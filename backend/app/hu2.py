"""Cursos, inscripción e itinerario personalizado de HU2."""

import hashlib
import json
import logging

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import ValidationError

from .auth import alumno_actual
from .catalogo import buscar_curso, cursos_catalogo
from .db import get_conn
from .esquemas import (
    CursoInscrito, CursosOut, InscripcionOut, ItinerarioGenerado,
    ItinerarioOut, ModuloItinerarioOut, PerfilOut, SesionItinerarioOut,
)
from .selector_hu2 import SelectorIA

router = APIRouter(prefix="/api/cursos", tags=["cursos e itinerarios"])
logger = logging.getLogger(__name__)


def obtener_selector():
    """Selector de IA (con plan B por reglas). Los tests lo sustituyen por un doble."""
    return SelectorIA()


def _curso_o_404(curso_id: str):
    curso = buscar_curso(curso_id)
    if curso is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso no disponible")
    return curso


def _perfil_o_404(conn: psycopg.Connection, alumno_id) -> dict:
    fila = conn.execute(
        """SELECT nivel, intereses, objetivo, disponibilidad_min, por_empresa
           FROM perfil WHERE alumno_id = %s""", (alumno_id,)
    ).fetchone()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Completa el formulario inicial")
    return PerfilOut.model_validate(fila).model_dump()


def _fingerprint(perfil: dict, mapa: dict) -> str:
    canonico = json.dumps({"perfil": perfil, "curso": mapa}, sort_keys=True,
                          ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _validar_itinerario(respuesta: dict, curso) -> ItinerarioGenerado:
    try:
        itinerario = ItinerarioGenerado.model_validate(respuesta)
    except ValidationError as exc:
        raise ValueError("El Selector devolvió un formato no válido") from exc
    dias = [sesion.dia for sesion in itinerario.sesiones]
    ids = [modulo.id for sesion in itinerario.sesiones for modulo in sesion.modulos]
    esperados = {modulo.id for modulo in curso.modulos}
    if dias != list(range(1, len(dias) + 1)) or len(ids) != len(esperados) or set(ids) != esperados:
        raise ValueError("El Selector omitió o inventó módulos o días")
    return itinerario


def _con_titulos(curso, sesiones: list[dict]) -> ItinerarioOut:
    titulos = {modulo.id: modulo.titulo for modulo in curso.modulos}
    return ItinerarioOut(
        curso_id=curso.id,
        sesiones=[SesionItinerarioOut(
            dia=sesion["dia"],
            modulos=[ModuloItinerarioOut(**modulo, titulo=titulos[modulo["id"]])
                     for modulo in sesion["modulos"]],
        ) for sesion in sesiones],
    )


def _progreso_real(alumno: dict, conn: psycopg.Connection, curso_id: str) -> int:
    """% del curso a partir de la montaña (HU6): cada módulo completado y el test final cuentan
    lo mismo. inscripcion.progreso no lo actualizaba nadie y la barra se quedaba en 0 (30/11)."""
    from . import progreso
    from .ia import catalogo
    try:
        estado = progreso.calcular_para(alumno, conn, catalogo.curso(curso_id))
    except Exception:
        logger.warning("No se pudo calcular el progreso de %s", curso_id, exc_info=True)
        return 0
    pasos = len(estado["modulos"]) + 1
    hechos = sum(m["estado"] == "completado" for m in estado["modulos"]) + bool(estado["test_final"]["aprobado"])
    return round(100 * hechos / pasos)


@router.get("", response_model=CursosOut)
def listar_cursos(
    alumno: dict = Depends(alumno_actual),
    conn: psycopg.Connection = Depends(get_conn),
):
    filas = conn.execute(
        "SELECT curso_id, progreso FROM inscripcion WHERE alumno_id = %s", (alumno["id"],)
    ).fetchall()
    inscritos = {fila["curso_id"]: _progreso_real(alumno, conn, fila["curso_id"]) for fila in filas}
    return CursosOut(
        inscritos=[CursoInscrito(**curso.model_dump(), progreso=inscritos[curso.id])
                   for curso in cursos_catalogo() if curso.id in inscritos],
        disponibles=[curso for curso in cursos_catalogo() if curso.id not in inscritos],
    )


@router.post("/{curso_id}/inscripciones", response_model=InscripcionOut)
def inscribir(
    curso_id: str,
    response: Response,
    alumno: dict = Depends(alumno_actual),
    conn: psycopg.Connection = Depends(get_conn),
):
    _curso_o_404(curso_id)
    _perfil_o_404(conn, alumno["id"])
    creada = conn.execute(
        """INSERT INTO inscripcion (alumno_id, curso_id) VALUES (%s, %s)
           ON CONFLICT DO NOTHING RETURNING curso_id""", (alumno["id"], curso_id)
    ).fetchone()
    response.status_code = status.HTTP_201_CREATED if creada else status.HTTP_200_OK
    return InscripcionOut(curso_id=curso_id)


@router.get("/{curso_id}/itinerario", response_model=ItinerarioOut)
def leer_itinerario(
    curso_id: str,
    alumno: dict = Depends(alumno_actual),
    conn: psycopg.Connection = Depends(get_conn),
    selector=Depends(obtener_selector),
):
    curso = _curso_o_404(curso_id)
    perfil = _perfil_o_404(conn, alumno["id"])
    inscripcion = conn.execute(
        """SELECT 1 FROM inscripcion WHERE alumno_id = %s AND curso_id = %s FOR UPDATE""",
        (alumno["id"], curso_id),
    ).fetchone()
    if inscripcion is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Inscríbete en el curso para ver su itinerario")
    mapa = {"id": curso.id, "modulos": [modulo.model_dump() for modulo in curso.modulos]}
    fingerprint = _fingerprint(perfil, mapa)
    guardado = conn.execute(
        """SELECT perfil_fingerprint, sesiones FROM itinerario
           WHERE alumno_id = %s AND curso_id = %s""", (alumno["id"], curso_id)
    ).fetchone()
    if guardado and guardado["perfil_fingerprint"] == fingerprint:
        return _con_titulos(curso, guardado["sesiones"])

    # El Selector solo recibe los campos cerrados del perfil y el id del curso.
    try:
        propuesta = selector.generar(perfil, mapa)
    except Exception as exc:
        logger.warning("Selector de HU2 no disponible: %s", type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "No se pudo preparar el itinerario. Inténtalo de nuevo.") from None
    try:
        itinerario = _validar_itinerario(propuesta, curso)
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "El itinerario recibido no es válido. Inténtalo de nuevo.") from None

    sesiones = itinerario.model_dump()["sesiones"]
    conn.execute(
        """INSERT INTO itinerario (alumno_id, curso_id, perfil_fingerprint, sesiones)
           VALUES (%s, %s, %s, %s)
           ON CONFLICT (alumno_id, curso_id) DO UPDATE SET
               perfil_fingerprint = EXCLUDED.perfil_fingerprint,
               sesiones = EXCLUDED.sesiones,
               creado_en = now()""",
        (alumno["id"], curso_id, fingerprint, Jsonb(sesiones)),
    )
    return _con_titulos(curso, sesiones)

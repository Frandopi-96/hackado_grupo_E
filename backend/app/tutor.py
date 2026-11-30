"""Datos que necesita el panel del tutor fuera de la capa de IA (HU8).

Los nombres de los alumnos solo los ve el tutor: los pone este endpoint en su panel. La IA
(Analizador) sigue trabajando con alias y nunca recibe nombres, emails ni identificadores.
Protegido con la misma clave de tutor (X-Token-Tutor) hasta que exista el rol de tutor.
"""

import psycopg
from fastapi import APIRouter, Depends

from .db import get_conn
from .ia.router import solo_tutor

router = APIRouter(prefix="/api/tutor", tags=["tutor"], dependencies=[Depends(solo_tutor)])


@router.get("/alumnos")
def alumnos(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Alumnos del curso con el nombre con el que se registraron (sin email ni contraseña)."""
    filas = conn.execute(
        """SELECT a.id, a.nombre, a.apellidos FROM alumno a JOIN perfil p ON p.alumno_id = a.id
            ORDER BY a.creado_en DESC""").fetchall()
    return {"alumnos": [{"id": str(f["id"]), "nombre": f"{f['nombre']} {f['apellidos']}".strip()} for f in filas]}

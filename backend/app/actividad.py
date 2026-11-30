"""Racha y puntos del alumno: el bucle diario de la app (como la racha de Duolingo).

No se guarda nada nuevo: se calcula con lo que ya existe.
- Días activos: vídeos completados (video_completado), eventos de estudio (ia_evento: preguntas
  de las secciones, tests previos, tarjetas) y mini retos (ia_intento).
- Puntos (XP): 50 por vídeo completado, 10 por pregunta acertada, 30 por mini reto aprobado
  y 5 por tarjeta repasada.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
from fastapi import APIRouter, Depends

from .auth import alumno_actual
from .db import get_conn
from .ia import almacen

router = APIRouter(prefix="/api/actividad", tags=["actividad"])
ZONA = ZoneInfo("Europe/Madrid")
PUNTOS = {"video": 50, "acierto": 10, "reto": 30, "tarjeta": 5}


def racha(dias: set[date], hoy: date) -> int:
    """Días seguidos con actividad hasta hoy. Si hoy aún no ha estudiado, cuenta hasta ayer:
    la racha no se pierde hasta que acaba el día."""
    dia = hoy if hoy in dias else hoy - timedelta(days=1)
    n = 0
    while dia in dias:
        n += 1
        dia -= timedelta(days=1)
    return n


@router.get("")
def ver_actividad(alumno: dict = Depends(alumno_actual), conn: psycopg.Connection = Depends(get_conn)) -> dict:
    alumno_id = str(alumno["id"])
    videos = conn.execute("SELECT completado_en FROM video_completado WHERE alumno_id = %s", (alumno["id"],)).fetchall()
    datos_ia = almacen.datos_del_alumno(alumno_id)
    eventos = datos_ia.get("ia_evento", [])
    intentos = datos_ia.get("ia_intento", [])

    dias = {v["completado_en"].astimezone(ZONA).date() for v in videos}
    dias |= {datetime.fromtimestamp(e["momento"], ZONA).date() for e in eventos + intentos}
    hoy = datetime.now(ZONA).date()

    aciertos = sum(1 for e in eventos if e["tipo"] == "respuesta_fragmento" and e["valor"] >= 1)
    tarjetas = sum(1 for e in eventos if e["tipo"] == "tarjeta")
    retos = len({i["video_id"] for i in intentos if i["aprobado"]})
    xp = (len(videos) * PUNTOS["video"] + aciertos * PUNTOS["acierto"]
          + retos * PUNTOS["reto"] + tarjetas * PUNTOS["tarjeta"])
    semana = [(hoy - timedelta(days=6 - i)) for i in range(7)]
    return {
        "racha": racha(dias, hoy),
        "hoy": hoy in dias,
        "xp": xp,
        "semana": [{"dia": d.isoformat(), "activo": d in dias} for d in semana],
    }

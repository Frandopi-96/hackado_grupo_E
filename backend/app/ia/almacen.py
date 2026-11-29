"""Memoria compartida de la red de agentes. Ningún agente llama a otro: todos leen y
escriben aquí, y el código decide qué pasa a cada uno.

Tablas (todas con prefijo ia_, separadas de las del backend):

    ia_cupo        consultas usadas al mes por alumno y agente
    ia_cache       decisiones reutilizables (itinerarios, correcciones de la misma respuesta)
    ia_llamada     registro de cada llamada a la IA: tokens, coste en €, latencia, resultado.
                   Sin texto ni alumno.
    ia_consulta    dudas al Profesor (texto YA filtrado) y su respuesta -> historial,
                   y Analizador (fichas y contenido que cuesta)
    ia_intento     correcciones de mini retos (HU9: «mis intentos se guardan»)
    ia_evento      lo que reporta la PWA: aciertos en preguntas, saltos, tarjetas...
    ia_alerta      avisos para un tutor humano (señales de riesgo, «necesita tutor»)
    ia_evaluacion  test previo o mini reto abierto: mientras lo está, no hay Profesor

Privacidad: el alumno aparece solo por su UUID interno; el texto que se guarda es el que
ya ha pasado el filtro (el mismo que vio la IA). Se borra a los config.DIAS_RETENCION días
(purgar) y al instante si el alumno lo pide (borrar_alumno).

Motor: la PostgreSQL de la aplicación (SPEC §6, entidades Intento, Consulta, Telemetría y
Ficha tutor), con las mismas credenciales que el backend y solo en tablas ia_*. SQLite solo
en los tests y en los scripts locales sin Docker (config.motor_bd). El SQL vale para los dos:
ids de texto generados aquí, fechas en segundos (DOUBLE PRECISION) y ON CONFLICT ...
RETURNING. El cupo se reserva con una sola sentencia, así que es atómico aunque lleguen
varias peticiones a la vez.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

log = logging.getLogger(__name__)

_ESQUEMA = [
    """CREATE TABLE IF NOT EXISTS ia_cupo (
        alumno_id TEXT NOT NULL, agente TEXT NOT NULL, mes TEXT NOT NULL,
        usados INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (alumno_id, agente, mes))""",
    """CREATE TABLE IF NOT EXISTS ia_cache (
        clave TEXT PRIMARY KEY, valor TEXT NOT NULL, creado DOUBLE PRECISION NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS ia_llamada (
        id TEXT PRIMARY KEY, momento DOUBLE PRECISION NOT NULL, request_id TEXT NOT NULL,
        agente TEXT NOT NULL, modelo TEXT NOT NULL, version_prompt TEXT NOT NULL,
        tokens_entrada INTEGER NOT NULL, tokens_salida INTEGER NOT NULL, tokens_cache INTEGER NOT NULL,
        coste_eur DOUBLE PRECISION NOT NULL, latencia_ms INTEGER NOT NULL,
        simulado INTEGER NOT NULL, resultado TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS ia_consulta (
        id TEXT PRIMARY KEY, alumno_id TEXT NOT NULL, momento DOUBLE PRECISION NOT NULL,
        video_id TEXT NOT NULL, fragmento_id TEXT NOT NULL, duda TEXT NOT NULL, respuesta TEXT NOT NULL,
        tipo TEXT NOT NULL, concepto TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ia_consulta_alumno ON ia_consulta (alumno_id, momento)",
    """CREATE TABLE IF NOT EXISTS ia_intento (
        id TEXT PRIMARY KEY, alumno_id TEXT NOT NULL, momento DOUBLE PRECISION NOT NULL,
        video_id TEXT NOT NULL, respuesta TEXT NOT NULL, criterios TEXT NOT NULL,
        nota DOUBLE PRECISION NOT NULL, aprobado INTEGER NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ia_intento_alumno ON ia_intento (alumno_id, momento)",
    """CREATE TABLE IF NOT EXISTS ia_evento (
        id TEXT PRIMARY KEY, alumno_id TEXT NOT NULL, momento DOUBLE PRECISION NOT NULL,
        tipo TEXT NOT NULL, video_id TEXT NOT NULL, fragmento_id TEXT NOT NULL, valor DOUBLE PRECISION NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ia_evento_alumno ON ia_evento (alumno_id, momento)",
    """CREATE TABLE IF NOT EXISTS ia_alerta (
        id TEXT PRIMARY KEY, alumno_id TEXT NOT NULL, momento DOUBLE PRECISION NOT NULL,
        origen TEXT NOT NULL, motivo TEXT NOT NULL, consulta_id TEXT NOT NULL, atendida INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS ia_evaluacion (
        alumno_id TEXT PRIMARY KEY, video_id TEXT NOT NULL, desde DOUBLE PRECISION NOT NULL)""",
]
TABLAS_DEL_ALUMNO = ("ia_cupo", "ia_consulta", "ia_intento", "ia_evento", "ia_alerta", "ia_evaluacion")

_preparadas: set[str] = set()
_cerrojo_esquema = threading.Lock()


def _destino() -> str:
    return "postgres" if config.motor_bd() == "postgres" else str(config.ruta_bd())


@contextmanager
def _conexion():
    """Una conexión por operación; al salir, commit (o rollback si hay error)."""
    if config.motor_bd() == "postgres":
        import psycopg

        from ..db import datos_conexion  # las mismas credenciales que el backend; solo tablas ia_*
        with psycopg.connect(**datos_conexion(), connect_timeout=3) as con:
            yield con
        return
    ruta = config.ruta_bd()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, timeout=10)
    try:
        with con:
            yield con
    finally:
        con.close()


def _preparar() -> None:
    destino = _destino()
    if destino in _preparadas:
        return
    with _cerrojo_esquema:  # varios hilos a la vez: solo uno crea las tablas
        if destino in _preparadas:
            return
        with _conexion() as con:
            if destino != "postgres":
                con.execute("PRAGMA journal_mode=WAL")  # SQLite: lecturas sin esperar a escrituras
            for sentencia in _ESQUEMA:
                con.execute(sentencia)
        _preparadas.add(destino)


def _sql(consulta: str, parametros: tuple = ()) -> list[dict]:
    """Ejecuta una sentencia escrita con ? y devuelve las filas como diccionarios."""
    _preparar()
    if config.motor_bd() == "postgres":
        consulta = consulta.replace("?", "%s")
    with _conexion() as con:
        cursor = con.execute(consulta, parametros)
        if cursor.description is None:
            return []
        columnas = [c[0] for c in cursor.description]
        return [dict(zip(columnas, fila, strict=True)) for fila in cursor.fetchall()]


def _id() -> str:
    return uuid.uuid4().hex


def mes_actual() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


# ---------- Cupos (reserva atómica: dos peticiones a la vez no pueden pasarse del límite) ----------

def usados(alumno_id: str, agente: str) -> int:
    filas = _sql("SELECT usados FROM ia_cupo WHERE alumno_id=? AND agente=? AND mes=?",
                 (alumno_id, agente, mes_actual()))
    return filas[0]["usados"] if filas else 0


def reservar_cupo(alumno_id: str, agente: str, limite: int) -> int | None:
    """Gasta una consulta ANTES de llamar a la IA. Devuelve las usadas tras reservar, o None
    si ya no quedan. Es una sola sentencia: no hay carrera entre comprobar y sumar."""
    if limite <= 0:
        return None
    filas = _sql(
        """INSERT INTO ia_cupo (alumno_id, agente, mes, usados) VALUES (?, ?, ?, 1)
           ON CONFLICT (alumno_id, agente, mes) DO UPDATE SET usados = ia_cupo.usados + 1
           WHERE ia_cupo.usados < ?
           RETURNING usados""",
        (alumno_id, agente, mes_actual(), limite))
    return filas[0]["usados"] if filas else None


def devolver_cupo(alumno_id: str, agente: str) -> None:
    """Si la IA falla, la consulta no cuenta."""
    _sql("UPDATE ia_cupo SET usados = usados - 1 WHERE alumno_id=? AND agente=? AND mes=? AND usados > 0",
         (alumno_id, agente, mes_actual()))


# ---------- Caché ----------

def leer_cache(clave: str):
    filas = _sql("SELECT valor FROM ia_cache WHERE clave=?", (clave,))
    return json.loads(filas[0]["valor"]) if filas else None


def guardar_cache(clave: str, valor) -> None:
    _sql("""INSERT INTO ia_cache (clave, valor, creado) VALUES (?, ?, ?)
            ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor, creado = excluded.creado""",
         (clave, json.dumps(valor, ensure_ascii=False), time.time()))


# ---------- Registro de llamadas (coste real, sin texto ni alumno) ----------

def registrar_llamada(agente: str, modelo: str, *, tokens_entrada: int = 0, tokens_salida: int = 0,
                      tokens_cache: int = 0, coste_eur: float = 0.0, latencia_ms: int = 0,
                      simulado: bool = False, resultado: str = "ok", version: str = "",
                      request_id: str = "") -> None:
    """resultado: ok | salida_invalida | timeout | http_error | circuito_abierto"""
    _sql("""INSERT INTO ia_llamada (id, momento, request_id, agente, modelo, version_prompt, tokens_entrada,
                                    tokens_salida, tokens_cache, coste_eur, latencia_ms, simulado, resultado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
         (_id(), time.time(), request_id, agente, modelo, version, tokens_entrada, tokens_salida,
          tokens_cache, coste_eur, latencia_ms, int(simulado), resultado))


def resumen_llamadas(incluir_simuladas: bool = False) -> list[dict]:
    filtro = "" if incluir_simuladas else "WHERE simulado = 0"
    return _sql(f"""SELECT agente, modelo, COUNT(*) AS llamadas,
                           AVG(tokens_entrada) AS tokens_entrada_medios, AVG(tokens_salida) AS tokens_salida_medios,
                           SUM(coste_eur) AS coste_total_eur, AVG(latencia_ms) AS latencia_media_ms,
                           MAX(latencia_ms) AS latencia_max_ms,
                           SUM(CASE WHEN resultado = 'ok' THEN 0 ELSE 1 END) AS errores
                    FROM ia_llamada {filtro} GROUP BY agente, modelo ORDER BY agente""")


def gasto_eur(desde: float = 0.0) -> float:
    filas = _sql("SELECT COALESCE(SUM(coste_eur), 0) AS total FROM ia_llamada WHERE simulado = 0 AND momento >= ?",
                 (desde,))
    return float(filas[0]["total"])


# ---------- Dudas al Profesor ----------

def guardar_consulta(alumno_id: str, video_id: str, fragmento_id: str, duda: str, respuesta: str,
                     tipo: str, concepto: str) -> str:
    """`duda` debe ser el texto YA filtrado (el que vio la IA), nunca el original."""
    purgar_si_toca()
    nuevo = _id()
    _sql("""INSERT INTO ia_consulta (id, alumno_id, momento, video_id, fragmento_id, duda, respuesta, tipo, concepto)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
         (nuevo, alumno_id, time.time(), video_id, fragmento_id, duda, respuesta, tipo, concepto))
    return nuevo


def consultas_del_alumno(alumno_id: str, ids: list[str]) -> list[dict]:
    """Solo las del propio alumno: un id ajeno simplemente no aparece."""
    if not ids:
        return []
    marcas = ", ".join("?" * len(ids))
    return _sql(f"SELECT * FROM ia_consulta WHERE alumno_id = ? AND id IN ({marcas}) ORDER BY momento",
                (alumno_id, *ids))


def consultas_desde(desde: float, alumno_id: str | None = None) -> list[dict]:
    if alumno_id:
        return _sql("SELECT * FROM ia_consulta WHERE momento >= ? AND alumno_id = ? ORDER BY momento",
                    (desde, alumno_id))
    return _sql("SELECT * FROM ia_consulta WHERE momento >= ? ORDER BY momento", (desde,))


# ---------- Intentos de mini retos ----------

def guardar_intento(alumno_id: str, video_id: str, respuesta: str, criterios: list[dict], nota: float) -> str:
    nuevo = _id()
    purgar_si_toca()
    _sql("""INSERT INTO ia_intento (id, alumno_id, momento, video_id, respuesta, criterios, nota, aprobado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
         (nuevo, alumno_id, time.time(), video_id, respuesta, json.dumps(criterios, ensure_ascii=False),
          nota, int(nota >= 5)))
    return nuevo


def intentos_desde(desde: float, alumno_id: str | None = None) -> list[dict]:
    filtro, parametros = ("AND alumno_id = ?", (desde, alumno_id)) if alumno_id else ("", (desde,))
    filas = _sql(f"SELECT * FROM ia_intento WHERE momento >= ? {filtro} ORDER BY momento", parametros)
    for f in filas:
        f["criterios"] = json.loads(f["criterios"])
    return filas


# ---------- Eventos de la PWA ----------

def registrar_eventos(alumno_id: str, eventos: list[dict]) -> int:
    ahora = time.time()
    purgar_si_toca()
    for e in eventos:
        _sql("""INSERT INTO ia_evento (id, alumno_id, momento, tipo, video_id, fragmento_id, valor)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
             (_id(), alumno_id, ahora, e["tipo"], e["video_id"], e.get("fragmento_id") or "", float(e.get("valor", 1))))
    return len(eventos)


def eventos_desde(desde: float, alumno_id: str | None = None) -> list[dict]:
    filtro, parametros = ("AND alumno_id = ?", (desde, alumno_id)) if alumno_id else ("", (desde,))
    return _sql(f"SELECT * FROM ia_evento WHERE momento >= ? {filtro} ORDER BY momento", parametros)


def alumnos_conocidos() -> list[str]:
    """Alumnos con algún rastro en la capa de IA (aunque esta semana no hayan entrado)."""
    filas = _sql("""SELECT alumno_id FROM ia_evento UNION SELECT alumno_id FROM ia_consulta
                    UNION SELECT alumno_id FROM ia_intento""")
    return sorted(f["alumno_id"] for f in filas)


def ultima_actividad(alumno_id: str) -> float | None:
    filas = _sql("""SELECT MAX(m) AS m FROM (
                        SELECT MAX(momento) AS m FROM ia_evento WHERE alumno_id = ?
                        UNION ALL SELECT MAX(momento) FROM ia_consulta WHERE alumno_id = ?
                        UNION ALL SELECT MAX(momento) FROM ia_intento WHERE alumno_id = ?) t""",
                 (alumno_id, alumno_id, alumno_id))
    return filas[0]["m"] if filas and filas[0]["m"] is not None else None


# ---------- Alertas para tutores humanos ----------

def crear_alerta(alumno_id: str, origen: str, motivo: str, consulta_id: str = "") -> str:
    nuevo = _id()
    _sql("""INSERT INTO ia_alerta (id, alumno_id, momento, origen, motivo, consulta_id, atendida)
            VALUES (?, ?, ?, ?, ?, ?, 0)""", (nuevo, alumno_id, time.time(), origen, motivo, consulta_id))
    log.warning("alerta para tutor (%s): %s", origen, motivo)  # sin texto del alumno
    return nuevo


def alertas(solo_pendientes: bool = True) -> list[dict]:
    filtro = "WHERE a.atendida = 0" if solo_pendientes else ""
    return _sql(f"""SELECT a.id, a.alumno_id, a.momento, a.origen, a.motivo, a.atendida,
                           c.duda, c.respuesta, c.video_id, c.fragmento_id
                    FROM ia_alerta a LEFT JOIN ia_consulta c ON c.id = a.consulta_id
                    {filtro} ORDER BY a.momento DESC""")


def atender_alerta(alerta_id: str) -> bool:
    return bool(_sql("UPDATE ia_alerta SET atendida = 1 WHERE id = ? RETURNING id", (alerta_id,)))


# ---------- Evaluaciones abiertas (sin Profesor durante el test previo o el mini reto) ----------

def abrir_evaluacion(alumno_id: str, video_id: str) -> None:
    _sql("""INSERT INTO ia_evaluacion (alumno_id, video_id, desde) VALUES (?, ?, ?)
            ON CONFLICT (alumno_id) DO UPDATE SET video_id = excluded.video_id, desde = excluded.desde""",
         (alumno_id, video_id, time.time()))


def cerrar_evaluacion(alumno_id: str) -> None:
    _sql("DELETE FROM ia_evaluacion WHERE alumno_id = ?", (alumno_id,))


def evaluacion_abierta(alumno_id: str) -> str | None:
    """Vídeo de la evaluación abierta, o None. Caduca sola a los config.MINUTOS_EVALUACION."""
    filas = _sql("SELECT video_id FROM ia_evaluacion WHERE alumno_id = ? AND desde >= ?",
                 (alumno_id, time.time() - config.MINUTOS_EVALUACION * 60))
    return filas[0]["video_id"] if filas else None


# ---------- RGPD ----------

def datos_del_alumno(alumno_id: str) -> dict:
    """Derecho de acceso: todo lo que la capa de IA guarda de este alumno."""
    return {t: _sql(f"SELECT * FROM {t} WHERE alumno_id = ?", (alumno_id,)) for t in TABLAS_DEL_ALUMNO}


def borrar_alumno(alumno_id: str) -> dict:
    """Derecho de supresión. El registro de llamadas no tiene alumno: no hay nada que borrar ahí."""
    borradas = {}
    for t in TABLAS_DEL_ALUMNO:
        borradas[t] = len(_sql(f"DELETE FROM {t} WHERE alumno_id = ? RETURNING alumno_id", (alumno_id,)))
    return borradas


_ultima_purga = 0.0


def purgar_si_toca() -> None:
    """Retención automática: como mucho una vez al día, en la primera escritura del día."""
    global _ultima_purga
    if time.time() - _ultima_purga >= 86400:
        _ultima_purga = time.time()
        log.info("retención: %s", purgar())


def purgar(dias: int | None = None) -> dict:
    """Borra lo que ha superado el plazo de retención. Lo lanza purgar_si_toca() una vez al día
    (y también se puede llamar a mano)."""
    limite = time.time() - (dias if dias is not None else config.DIAS_RETENCION) * 86400
    borradas = {t: len(_sql(f"DELETE FROM {t} WHERE momento < ? RETURNING id", (limite,)))
                for t in ("ia_consulta", "ia_intento", "ia_evento", "ia_alerta")}
    # Las correcciones en caché del Examinador también caducan (los itinerarios no: no son de nadie).
    borradas["ia_cache"] = len(_sql("DELETE FROM ia_cache WHERE substr(clave, 1, 11) = ? AND creado < ? RETURNING clave",
                                    ("examinador:", limite)))
    borradas["ia_llamada"] = len(_sql("DELETE FROM ia_llamada WHERE momento < ? RETURNING id",
                                      (time.time() - config.DIAS_RETENCION_LLAMADAS * 86400,)))
    return borradas

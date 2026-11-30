"""Montaña del curso: progreso, objetos del montañista e insignia (HU6).

Diseño, reglas y dudas: PLAN_hu6.md. Especificación: docs/MONTANA.md (§7).

- El progreso NO se guarda: se calcula en cada petición a partir de video_completado
  (HU4 por test, HU3 viendo el vídeo), del catálogo y del itinerario del alumno (HU2).
- Las recompensas salen de "recompensas" en datos/catalogo.json.
- Solo se guarda qué objetos ha equipado el alumno (tabla personaje_objeto).
- Todo es del alumno de la sesión: nunca se recibe un alumno por parámetro.
- Nada de esto se envía a la IA (SPEC §6, entidad "Recompensas y personaje").
- Reto obligatorio y test final (evaluacion.py): un módulo solo se completa con su mini reto
  aprobado, también si es opcional; la cima y la insignia llegan al aprobar el test final.
"""

import logging
import threading
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import perfil as perfil_alumno
from .auth import alumno_actual
from .db import conectar, get_conn
from .ia import almacen, catalogo, formulario
from .ia.agentes import selector

log = logging.getLogger(__name__)

router = APIRouter(tags=["montaña"])

# Tabla propia de la HU6. Mientras no esté en db.ESQUEMA se crea la primera vez que hace
# falta (ver _asegurar_tabla). Cómo integrarla en db.py: PLAN_hu6.md, §5.1.
ESQUEMA_PROGRESO = """
CREATE TABLE IF NOT EXISTS personaje_objeto (
    alumno_id      UUID NOT NULL REFERENCES alumno(id) ON DELETE CASCADE,
    objeto         TEXT NOT NULL,
    equipado       BOOLEAN NOT NULL,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (alumno_id, objeto)
);
"""

_tabla_lista = False
_cerrojo = threading.Lock()


def _asegurar_tabla() -> None:
    """Crea personaje_objeto una vez por proceso, en una conexión propia."""
    global _tabla_lista
    if _tabla_lista:
        return
    with _cerrojo:
        if not _tabla_lista:
            with conectar() as conn:
                conn.execute(ESQUEMA_PROGRESO)
            _tabla_lista = True


# ---------- Modelos ----------

EstadoModulo = Literal["completado", "actual", "bloqueado"]


class ModuloOut(BaseModel):
    id: int
    titulo: str
    estado: EstadoModulo
    saltado: bool = Field(description="Módulo opcional del itinerario que cuenta como hecho sin hacerlo: no da objeto")
    videos_completados: int = Field(ge=0)
    videos_total: int = Field(ge=0)
    reto_video_id: str | None = Field(default=None, description="Vídeo cuyo mini reto es el reto obligatorio del módulo")
    reto_aprobado: bool | None = Field(default=None, description="null si el módulo no tiene reto")


class TestFinalOut(BaseModel):
    desbloqueado: bool = Field(description="Todos los módulos completados")
    aprobado: bool


class ObjetoOut(BaseModel):
    id: str
    nombre: str
    modulo: int = Field(description="Módulo que lo desbloquea")
    desbloqueado: bool
    equipado: bool


class ProgresoOut(BaseModel):
    """Contrato de MONTANA §7.2, con campos añadidos. Comprueba las reglas de §7.3."""

    curso_id: str
    modulos: list[ModuloOut] = Field(min_length=1)
    modulo_actual: int | None = Field(description="Parada donde está el montañista; null en la cima")
    objetos: list[ObjetoOut]
    insignia: bool
    test_final: TestFinalOut | None = None

    @model_validator(mode="after")
    def _reglas(self):
        estados = [m.estado for m in self.modulos]
        n = next((i for i, e in enumerate(estados) if e != "completado"), len(estados))
        resto = estados[n:]
        if resto and (resto[0] != "actual" or any(e != "bloqueado" for e in resto[1:])):
            raise ValueError(f"Secuencia de estados no válida: {estados}")
        actual = self.modulos[n].id if resto else None
        if self.modulo_actual != actual:
            raise ValueError("modulo_actual no coincide con el módulo en estado 'actual'")
        if self.insignia and resto:
            raise ValueError("La insignia solo se consigue en la cima")
        for o in self.objetos:
            if o.equipado and not o.desbloqueado:
                raise ValueError(f"El objeto {o.id} está equipado sin estar desbloqueado")
        return self


class EquiparIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # que no se cuele un alumno_id

    objeto: str = Field(min_length=1, max_length=40)
    equipado: bool


class EquiparOut(BaseModel):
    objeto: str
    equipado: bool
    equipados: list[str] = Field(description="Todos los objetos equipados del alumno, en el orden del catálogo")


# ---------- Cálculo ----------

def _recompensas() -> list[dict]:
    return catalogo.catalogo().get("recompensas", [])


def _videos_hechos(conn: psycopg.Connection, alumno_id) -> set[str]:
    filas = conn.execute("SELECT video_id FROM video_completado WHERE alumno_id = %s", (alumno_id,)).fetchall()
    return {f["video_id"] for f in filas}


def _equipados_guardados(conn: psycopg.Connection, alumno_id) -> set[str]:
    filas = conn.execute(
        "SELECT objeto FROM personaje_objeto WHERE alumno_id = %s AND equipado", (alumno_id,)).fetchall()
    return {f["objeto"] for f in filas}


def _videos_opcionales(alumno: dict, conn: psycopg.Connection, curso_id: str) -> set[str]:
    """Vídeos que el itinerario del alumno (HU2) marca como opcionales.

    El itinerario no se guarda por alumno: se lee la decisión que el Selector dejó en caché
    para sus respuestas del formulario, SIN generar nada ni llamar a la IA. Si no hay
    itinerario en caché o algo falla, no hay opcionales (todo cuenta como recomendado).
    Riesgo y alternativa: PLAN_hu6.md, D1.
    """
    try:
        datos = perfil_alumno.leer_perfil(alumno=alumno, conn=conn)
    except HTTPException:
        return set()  # aún no ha hecho el formulario: no hay itinerario
    try:
        # Mismo camino que POST /api/ia/itinerario, para obtener la misma clave de caché.
        peticion = selector.PeticionItinerario(curso_id=curso_id, respuestas=dict(datos))
        respuestas = formulario.validar(peticion.respuestas)
        guardado = almacen.leer_cache(selector.clave_cache(curso_id, respuestas))
        if not guardado:
            return set()
        salida = selector.SalidaSelector.model_validate(guardado)
    except Exception:
        log.warning("montaña: no se ha podido leer el itinerario; se ignoran los opcionales", exc_info=True)
        return set()
    if respuestas.get("nivel") == "nunca":  # misma regla de código que el Selector
        return set()
    return selector.videos_opcionales(salida, catalogo.mapa_curso(curso_id))


def calcular(curso: dict, hechos: set[str], opcionales: set[str], equipados: set[str],
             retos: set[int] | None = None, test_final: bool | None = None) -> dict:
    """Estado de la montaña. Función pura: reglas en PLAN_hu6.md, §3.

    Con `retos` (módulos con el reto aprobado), un módulo con reto no se completa sin él.
    Con `test_final`, la insignia exige además haberlo aprobado. Sin ellos (None), reglas de
    PLAN_hu6.md tal cual."""
    from .evaluacion import reto_de_modulo

    modulos, en_orden = [], True
    estado_por_modulo, saltado_por_modulo = {}, {}
    for m in curso["modulos"]:
        ids = [v["id"] for v in m["videos"]]
        completos = sum(v in hechos for v in ids)
        todos_hechos = completos == len(ids)
        opcional = bool(ids) and all(v in opcionales for v in ids)
        video_reto = reto_de_modulo(m)
        reto_ok = None if video_reto is None or retos is None else m["id"] in retos
        hecho = all(v in hechos or v in opcionales for v in ids) and reto_ok is not False
        saltado = opcional and not todos_hechos

        if en_orden and hecho:
            estado = "completado"
        elif en_orden:
            estado, en_orden = "actual", False
        else:
            estado = "bloqueado"
        estado_por_modulo[m["id"]] = estado
        saltado_por_modulo[m["id"]] = saltado and estado == "completado"
        modulos.append({"id": m["id"], "titulo": m["titulo"], "estado": estado,
                        "saltado": saltado_por_modulo[m["id"]],
                        "videos_completados": completos, "videos_total": len(ids),
                        "reto_video_id": video_reto["id"] if video_reto else None, "reto_aprobado": reto_ok})

    objetos, insignia = [], False
    for r in _recompensas():
        completado = estado_por_modulo.get(r["modulo"]) == "completado"
        desbloqueado = completado and not saltado_por_modulo.get(r["modulo"], False)
        objetos.append({"id": r["objeto"], "nombre": r["nombre"], "modulo": r["modulo"],
                        "desbloqueado": desbloqueado,
                        "equipado": desbloqueado and r["objeto"] in equipados})
        if r.get("insignia") and completado:
            insignia = True

    actual = next((m["id"] for m in modulos if m["estado"] == "actual"), None)
    todos = actual is None
    if test_final is not None:
        insignia = insignia and test_final
    return {"curso_id": curso["id"], "modulos": modulos, "modulo_actual": actual,
            "objetos": objetos, "insignia": insignia,
            "test_final": {"desbloqueado": todos, "aprobado": bool(test_final) and todos}}


def _progreso(alumno: dict, conn: psycopg.Connection, curso: dict) -> dict:
    from . import evaluacion

    return calcular(curso,
                    _videos_hechos(conn, alumno["id"]),
                    _videos_opcionales(alumno, conn, curso["id"]),
                    _equipados_guardados(conn, alumno["id"]),
                    retos=evaluacion.retos_aprobados(conn, alumno["id"], curso["id"]),
                    test_final=evaluacion.test_final_aprobado(conn, alumno["id"], curso["id"]))


def calcular_para(alumno: dict, conn: psycopg.Connection, curso: dict) -> dict:
    """Progreso del alumno en un curso (lo usa evaluacion.py)."""
    _asegurar_tabla()
    return _progreso(alumno, conn, curso)


# ---------- Endpoints ----------

@router.get("/api/cursos/{curso_id}/progreso", response_model=ProgresoOut)
def ver_progreso(curso_id: str, alumno: dict = Depends(alumno_actual),
                 conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Montaña del curso para el alumno de la sesión: paradas, módulo actual, objetos e insignia."""
    try:
        curso = catalogo.curso(curso_id)
    except catalogo.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso no encontrado") from None
    _asegurar_tabla()
    return _progreso(alumno, conn, curso)


@router.post("/api/personaje/equipar", response_model=EquiparOut)
def equipar(datos: EquiparIn, alumno: dict = Depends(alumno_actual),
            conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Equipa o quita un objeto del montañista. Solo se pueden equipar los desbloqueados."""
    recompensas = {r["objeto"]: r for r in _recompensas()}
    if datos.objeto not in recompensas:
        raise HTTPException(422, "Objeto desconocido")
    _asegurar_tabla()

    # Un objeto está desbloqueado si lo está en algún curso (hoy solo hay uno).
    estados = [_progreso(alumno, conn, c) for c in catalogo.cursos()]
    desbloqueados = {o["id"] for p in estados for o in p["objetos"] if o["desbloqueado"]}

    if datos.equipado and datos.objeto not in desbloqueados:
        modulo = recompensas[datos.objeto]["modulo"]
        raise HTTPException(status.HTTP_409_CONFLICT, f"Completa el módulo {modulo} para desbloquear este objeto")

    conn.execute(
        """INSERT INTO personaje_objeto (alumno_id, objeto, equipado) VALUES (%s, %s, %s)
           ON CONFLICT (alumno_id, objeto) DO UPDATE SET equipado = EXCLUDED.equipado, actualizado_en = now()""",
        (alumno["id"], datos.objeto, datos.equipado),
    )
    guardados = _equipados_guardados(conn, alumno["id"])
    equipados = [o for o in recompensas if o in guardados and o in desbloqueados]
    return {"objeto": datos.objeto, "equipado": datos.equipado, "equipados": equipados}

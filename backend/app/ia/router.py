"""Endpoints de IA (/api/ia/...) y catálogo público (/api/catalogo).

Seguridad:
- Los endpoints del alumno exigen sesión (auth.alumno_actual). El alumno sale de la cookie
  de sesión, nunca del cuerpo de la petición: nadie puede gastar el cupo de otro.
- El Selector lee las respuestas del formulario del perfil guardado (perfil.leer_perfil),
  no de la petición: la IA solo ve lo que el alumno contestó en la HU1.
- El estado de evaluación (test previo o mini reto abierto) lo guarda el servidor: el
  Profesor no depende de que el móvil diga la verdad.
- Lo de tutor (Analizador, alertas, coste) se protege, hasta que exista ese rol,
  con la cabecera X-Token-Tutor (IA_TOKEN_TUTOR en .env). Sin token configurado, no se abre.
- RGPD: el alumno puede ver (GET) y borrar (DELETE) lo que la IA guarda de él en /mis-datos.
"""

from __future__ import annotations

import copy
import hmac
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from ..auth import alumno_actual
from ..perfil import leer_perfil
from . import almacen, analitica, catalogo, config, formulario, privacidad
from .agentes import analizador, examinador, profesor, selector
from .prompts import cargar

router = APIRouter(prefix="/api/ia", tags=["IA"])
AGENTES_DE_TEXTO = ("selector", "profesor", "examinador", "analizador", "recortador", "analizador_grupo", "analizador_contenido", "analizador_panel")
router_catalogo = APIRouter(prefix="/api/catalogo", tags=["Catálogo"])


def solo_tutor(x_token_tutor: str = Header(default="")) -> None:
    esperado = config.token_tutor()
    if not esperado:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Panel de tutor no configurado (IA_TOKEN_TUTOR)")
    if not hmac.compare_digest(x_token_tutor, esperado):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo para tutores")


# ---------- Públicos ----------

@router.get("/estado")
def estado() -> dict:
    """Proveedor y modelos en uso. No expone claves."""
    return {
        "modo": config.modo(),
        "proveedor": "Scaleway Generative APIs (París, UE)" if config.modo() == "scaleway" else "Simulado",
        "agentes": {a: {"modelo": cargar(a).modelo, "version": cargar(a).version, "plazo_s": cargar(a).plazo_s}
                    for a in AGENTES_DE_TEXTO} | {"transcriptor": {"modelo": config.modelo("transcripcion")}},
        "cupos_mes": {"profesor": config.cupo("profesor"), "examinador": config.cupo("examinador")},
    }


@router.get("/formulario")
def formulario_inicial() -> dict:
    """Preguntas del formulario inicial (HU1) con solo id y texto: el mapeo a vídeos es interno."""
    return {"preguntas": [
        {k: v for k, v in p.items() if k != "solo_codigo"}
        | {"opciones": [{"id": o["id"], "texto": o["texto"]} for o in p["opciones"]]}
        for p in formulario.definicion()["preguntas"]]}


class TextoFiltro(BaseModel):
    texto: str = Field(max_length=2000)


@router.post("/filtro")
def probar_filtro(t: TextoFiltro) -> dict:
    """Enseña qué saldría hacia la IA. No llama a la IA: sirve para la demo de privacidad."""
    r = privacidad.filtrar(t.texto)
    return {"texto_enviado": r.texto, "datos_quitados": r.detectados, "posible_inyeccion": r.posible_inyeccion}


@router_catalogo.get("")
def catalogo_publico() -> dict:
    """Catálogo tal y como lo descarga la PWA: sin las soluciones de los mini retos ni las
    respuestas del test previo (si llegaran al móvil, el alumno podría copiarlas). El test
    previo se corrige en el servidor (/api/videos/{id}/test)."""
    datos = copy.deepcopy(catalogo.catalogo())
    for m in datos["modulos"]:
        for v in m["videos"]:
            if v.get("mini_reto"):
                v["mini_reto"].pop("solucion_referencia", None)
            for p in v.get("test_previo") or []:
                p.pop("correcta", None)
                p.pop("explicacion", None)
    return datos


# ---------- Alumno (con sesión) ----------

class PeticionItinerario(BaseModel):
    curso_id: str | None = None


@router.post("/itinerario")
async def itinerario(p: PeticionItinerario, perfil: dict = Depends(leer_perfil)) -> dict:
    """HU2. Usa las respuestas del formulario guardadas en /api/perfil (404 si aún no hay)."""
    try:
        plan, metricas = await selector.generar(selector.PeticionItinerario(curso_id=p.curso_id, respuestas=perfil))
    except formulario.RespuestaInvalida as e:
        raise HTTPException(422, str(e)) from e
    except catalogo.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    return plan | {"metricas": metricas}


class Duda(BaseModel):
    duda: str = Field(min_length=2, max_length=1000)
    video_id: str
    fragmento_id: str | None = None
    segundo: float | None = None
    consulta_previa_ids: list[str] = Field(default_factory=list, max_length=profesor.MAX_PREVIAS)


@router.post("/profesor")
async def preguntar(d: Duda, alumno: dict = Depends(alumno_actual), perfil: dict = Depends(leer_perfil)) -> dict:
    """HU5. El nivel sale del perfil del alumno, no de la petición. Para seguir una conversación,
    manda los `consulta_id` de las respuestas anteriores en `consulta_previa_ids`."""
    try:
        return await profesor.responder(profesor.PeticionProfesor(
            alumno_id=str(alumno["id"]), nombre_alumno=alumno.get("nombre", ""), nivel=perfil["nivel"],
            **d.model_dump()))
    except catalogo.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e


class RespuestaReto(BaseModel):
    video_id: str
    respuesta: str = Field(min_length=1, max_length=2000)


@router.get("/reto/{video_id}")
def abrir_reto(video_id: str, alumno: dict = Depends(alumno_actual)) -> dict:
    """HU9. Enunciado y criterios del mini reto (sin la solución). Abre la evaluación: hasta que
    lo corrija o caduque, el Profesor no responde."""
    try:
        reto = examinador.reto_publico(video_id)
    except catalogo.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    almacen.abrir_evaluacion(str(alumno["id"]), video_id)
    return reto


@router.post("/evaluacion/{video_id}/abrir", status_code=204)
def abrir_evaluacion(video_id: str, alumno: dict = Depends(alumno_actual)) -> None:
    """Al empezar un test previo (HU4). Mientras está abierta, sin Profesor."""
    try:
        catalogo.video(video_id)
    except catalogo.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e
    almacen.abrir_evaluacion(str(alumno["id"]), video_id)


@router.post("/evaluacion/cerrar", status_code=204)
def cerrar_evaluacion(alumno: dict = Depends(alumno_actual)) -> None:
    almacen.cerrar_evaluacion(str(alumno["id"]))


@router.post("/examinador")
async def corregir(r: RespuestaReto, alumno: dict = Depends(alumno_actual)) -> dict:
    """HU9. Corrige, guarda el intento y cierra la evaluación."""
    try:
        return await examinador.corregir(examinador.PeticionExaminador(
            alumno_id=str(alumno["id"]), nombre_alumno=alumno.get("nombre", ""), **r.model_dump()))
    except catalogo.NoEncontrado as e:
        raise HTTPException(404, str(e)) from e


@router.get("/cupos")
def cupos(alumno: dict = Depends(alumno_actual)) -> dict:
    """Consultas usadas este mes por el alumno con sesión."""
    return {a: {"usados": almacen.usados(str(alumno["id"]), a), "limite": config.cupo(a)}
            for a in ("profesor", "examinador")}


class Evento(BaseModel):
    """Lo que la PWA sabe y la IA necesita para el Analizador."""
    tipo: Literal["respuesta_fragmento", "fragmento_visto", "salto_video", "tarjeta", "video_completado", "test_previo"]
    video_id: str = Field(max_length=40)
    fragmento_id: str | None = Field(default=None, max_length=60)
    # 1 = acierto / aprobado, 0 = fallo. En fragmento_visto, la parte de la sección que vio de verdad;
    # en salto_video, la parte que se saltó (botón, barra, teclado…).
    valor: float = Field(default=1, ge=0, le=1)


class Eventos(BaseModel):
    eventos: list[Evento] = Field(min_length=1, max_length=100)


@router.post("/eventos")
def registrar_eventos(e: Eventos, alumno: dict = Depends(alumno_actual)) -> dict:
    """La PWA los manda por lotes (también al recuperar la conexión tras el Modo 4G)."""
    return {"guardados": almacen.registrar_eventos(str(alumno["id"]), [x.model_dump() for x in e.eventos])}


@router.get("/mis-datos")
def mis_datos(alumno: dict = Depends(alumno_actual)) -> dict:
    """RGPD, derecho de acceso: todo lo que la capa de IA guarda del alumno."""
    return almacen.datos_del_alumno(str(alumno["id"]))


@router.delete("/mis-datos")
def borrar_mis_datos(alumno: dict = Depends(alumno_actual)) -> dict:
    """RGPD, derecho de supresión: borra al momento dudas, intentos, eventos, alertas y cupos."""
    return {"borrado": almacen.borrar_alumno(str(alumno["id"]))}


# ---------- Tutor ----------

class PeticionAnalizador(BaseModel):
    alumnos: list[analizador.SemanaAlumno] = Field(max_length=500)
    hoy: date | None = None


@router.post("/analizador", dependencies=[Depends(solo_tutor)])
async def analizar(p: PeticionAnalizador) -> dict:
    """HU8. Pendiente de integración: sustituir X-Token-Tutor por el rol de tutor cuando exista."""
    return await analizador.informe(p.alumnos, p.hoy)


_informes: dict[date, dict] = {}   # el informe del día, en memoria: recargar la página no paga otra vez


@router.get("/tutor/informe", dependencies=[Depends(solo_tutor)])
async def informe_semanal(hoy: date | None = None, regenerar: bool = False) -> dict:
    """HU8. Ficha semanal de todos los alumnos con rastro en la red, montada desde lo guardado.
    Se genera una vez al día; `regenerar=true` lo vuelve a pedir a la IA."""
    dia = hoy or date.today()
    if regenerar or dia not in _informes:
        alumnos = [analizador.construir_semana(a, hoy) for a in almacen.alumnos_conocidos()]
        informe = await analizador.informe(alumnos, hoy)
        if informe.get("degradado"):
            return informe  # incompleto (la IA falló en algún lote): no se guarda, el siguiente lo reintenta
        _informes.clear()
        _informes[dia] = informe
    return _informes[dia]


@router.get("/tutor/analitica", dependencies=[Depends(solo_tutor)])
def ver_analitica(dias: int = 14, alumno_id: str | None = None) -> dict:
    """Cifras y series para las gráficas del panel del tutor, del grupo o de un alumno.
    Código, sin IA: instantáneo y gratis."""
    return analitica.calcular(dias=max(7, min(dias, 60)), alumno_id=alumno_id)


_lecturas: dict[tuple[date, int], dict] = {}   # una lectura al día por periodo: recargar no paga otra vez


@router.get("/tutor/analitica/lectura", dependencies=[Depends(solo_tutor)])
async def leer_graficas(dias: int = 14, regenerar: bool = False) -> dict:
    """El Analizador interpreta las gráficas del grupo (nunca la ficha de un alumno).
    Bajo demanda y en caché diaria; sin datos suficientes o si la IA falla, reglas de código."""
    dias = max(7, min(dias, 60))
    clave = (date.today(), dias)
    if regenerar or clave not in _lecturas:
        datos = analitica.para_ia(analitica.calcular(dias=dias))
        _lecturas.clear()
        _lecturas[clave] = await analizador.lectura_panel(datos)
    return _lecturas[clave]


@router.get("/tutor/alertas", dependencies=[Depends(solo_tutor)])
def ver_alertas(pendientes: bool = True) -> dict:
    """Avisos para un humano (señales de riesgo, «necesita tutor»), con la duda filtrada."""
    return {"alertas": almacen.alertas(pendientes)}


@router.post("/tutor/alertas/{alerta_id}/atendida", status_code=204, dependencies=[Depends(solo_tutor)])
def marcar_atendida(alerta_id: str) -> None:
    if not almacen.atender_alerta(alerta_id):
        raise HTTPException(404, "alerta no encontrada")


@router.get("/coste", dependencies=[Depends(solo_tutor)])
def coste(incluir_simuladas: bool = False) -> dict:
    """Coste medido de las llamadas reales y proyección a 1.200 alumnos con los cupos del SPEC."""
    filas = almacen.resumen_llamadas(incluir_simuladas)
    por_agente = {f["agente"]: f for f in filas}
    usos_mes = {"selector": 1, "profesor": config.cupo("profesor"),
                "examinador": config.cupo("examinador"), "analizador": 4 / analizador.TAM_LOTE}
    proyeccion = {}
    for agente, usos in usos_mes.items():
        f = por_agente.get(agente)
        if f and f["llamadas"]:
            medio = f["coste_total_eur"] / f["llamadas"]
            proyeccion[agente] = {"coste_medio_llamada_eur": round(medio, 6),
                                  "usos_mes_alumno": usos,
                                  "por_alumno_mes_eur": round(medio * usos, 5)}
    total = sum(p["por_alumno_mes_eur"] for p in proyeccion.values())
    return {
        "medido": filas,
        "proyeccion_peor_caso": proyeccion,
        "total_por_alumno_mes_eur": round(total, 4),
        "total_1200_alumnos_mes_eur": round(total * 1200, 2),
        "nota": "Peor caso: todos los alumnos agotan su cupo. Se proyecta solo con los agentes ya medidos.",
    }

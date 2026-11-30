"""Agente Analizador de datos (HU8). Instrucciones: agentes/analizador.md

Ficha semanal por alumno para los 6 tutores.

- Las ALERTAS (rojo / ámbar) las calcula el código con reglas fijas y explicables:
  quién está en riesgo no lo decide un modelo de lenguaje.
- La IA redacta el resumen de cada alumno, una acción concreta para el tutor y los
  conceptos que más cuestan al grupo.
- Pseudonimización reforzada: ni siquiera el UUID sale hacia la IA. Cada informe usa
  alias nuevos (A1, A2...) y la tabla alias -> alumno solo existe en memoria del backend
  durante la petición.
- Map-reduce con IA: un lote por llamada (TAM_LOTE alumnos) con fichas, conceptos y un
  resumen del lote; después el código une los conceptos sin repetir y cuenta las alertas,
  y una llamada más (agentes/analizador_grupo.md) escribe un único resumen del grupo con
  prioridades. Con un solo lote vale su resumen.
- construir_semana() monta los datos de cada alumno desde la memoria de la red
  (ia_consulta, ia_intento, ia_evento): nadie tiene que mandarlos a mano.
- Contenido que cuesta (agentes/analizador_contenido.md): el mismo informe dice qué
  fragmentos del curso cuestan más, con números agregados por el código y sin nada por
  alumno, y propone FAQ en borrador para el creador. Sin datos suficientes, sin IA.
- Lectura de las gráficas del panel (agentes/analizador_panel.md): qué dicen la retención por
  sección, el fallo por vídeo y la actividad, con hasta 3 acciones para el tutor. Solo agregados
  del grupo; cada porcentaje que cite se comprueba contra los datos. Sin datos o si la IA falla,
  la escriben unas reglas de código.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .. import almacen, catalogo, cliente, privacidad
from ..prompts import cargar

log = logging.getLogger(__name__)

TAM_LOTE = 8  # con todas las dudas, cada alumno ocupa más: lotes pequeños


class Duda(BaseModel):
    """Una duda enviada al Profesor esta semana (se guarda al responderla)."""
    texto: str = Field(max_length=1000)
    concepto: str = ""                 # etiqueta que puso el Profesor
    tipo: str = ""                     # duda_contenido | fuera_de_tema | necesita_tutor
    video: str = ""                    # título del vídeo o fragmento
    respuesta_ia: str = Field(default="", max_length=2000)  # lo que respondió el Profesor
    fecha: date | None = None


class RetoSemana(BaseModel):
    video: str = ""
    nota: float
    criterios_no_cumplidos: list[str] = Field(default_factory=list)


class SemanaAlumno(BaseModel):
    """Toda la actividad de aprendizaje de un alumno en la semana. Lo que identifica a la
    persona (alumno_id) se queda en el servidor; el resto se pseudonimiza y se filtra."""
    alumno_id: str
    # Contexto (respuestas cerradas del formulario inicial y progreso)
    nivel_inicial: str | None = None
    objetivo: str | None = None
    progreso_curso_pct: float | None = None
    modulo_actual: int = 1
    # Actividad
    dias_activos: int = 0
    ultima_actividad: date | None = None
    sesiones: int = 0
    minutos_estudio: int = 0
    videos_completados: int = 0
    fragmentos_vistos: int = 0
    saltos_video: int = 0                 # secciones del vídeo que se saltó (botón, barra o teclado)
    secciones_terminadas: int = 0         # secciones del vídeo que llegó a reproducir hasta su final
    visto_medio_pct: int | None = None    # de media, qué parte de cada sección vio de verdad
    salta_y_falla: int = 0                # secciones que se saltó y cuya pregunta después falló
    tests_previos_aprobados: int = 0      # vídeos dados por vistos con el test previo (HU4)
    opcionales_saltados: int = 0
    # Resultados
    aciertos: int = 0
    fallos: int = 0
    aciertos_por_concepto: dict[str, int] = Field(default_factory=dict)
    fallos_por_concepto: dict[str, int] = Field(default_factory=dict)
    notas_retos: list[float] = Field(default_factory=list)
    retos: list[RetoSemana] = Field(default_factory=list)
    tarjetas_repasadas: int = 0           # Modo 4G
    tarjetas_acertadas: int = 0
    # Dudas al Profesor
    conceptos_dudas: list[str] = Field(default_factory=list)
    dudas: list[Duda] = Field(default_factory=list, max_length=100)

    @field_validator("dudas", mode="before")
    @classmethod
    def _dudas_como_texto(cls, v):
        # Compatibilidad: también se acepta una lista de textos
        return [{"texto": d} if isinstance(d, str) else d for d in (v or [])]


class FichaIA(BaseModel):
    alias: str
    resumen: str = Field(max_length=500)
    dificultades: str = Field(default="", max_length=400)   # qué no entiende, según sus dudas y fallos
    accion_tutor: str = Field(max_length=300)


class Concepto(BaseModel):
    concepto: str
    motivo: str = Field(max_length=250)


class SalidaAnalizador(BaseModel):
    fichas: list[FichaIA]
    conceptos_problematicos: list[Concepto] = Field(default_factory=list, max_length=5)
    resumen_grupo: str = Field(max_length=600)


class SalidaGrupo(BaseModel):
    resumen_grupo: str = Field(max_length=900)
    prioridades: list[str] = Field(default_factory=list, max_length=3)


def alertas(a: SemanaAlumno, hoy: date) -> tuple[str, list[str]]:
    """Reglas fijas. Devuelve (nivel, motivos). nivel: 'rojo', 'ambar' o 'verde'."""
    rojo, ambar = [], []
    dias = (hoy - a.ultima_actividad).days if a.ultima_actividad else None
    if dias is None or dias > 7:
        rojo.append("Sin actividad en los últimos 7 días")
    elif dias > 4:
        ambar.append(f"{dias} días sin entrar")
    respondidas = a.aciertos + a.fallos
    if respondidas >= 5:
        tasa = a.aciertos / respondidas
        if tasa < 0.5:
            rojo.append(f"Acierta solo el {tasa:.0%} de las preguntas")
        elif tasa < 0.65:
            ambar.append(f"Acierta el {tasa:.0%} de las preguntas")
    if a.notas_retos and sum(a.notas_retos) / len(a.notas_retos) < 5:
        ambar.append("Suspende los mini retos de media")
    secciones = a.secciones_terminadas + a.saltos_video
    if a.saltos_video >= 3 and a.saltos_video / max(secciones, 1) > 0.5:
        ambar.append(f"Se salta {a.saltos_video} de {secciones} secciones del vídeo")
    if a.salta_y_falla >= 2:
        ambar.append(f"Se salta partes del vídeo y luego falla sus preguntas ({a.salta_y_falla} veces)")
    if any(d.tipo == "necesita_tutor" or privacidad.senales_de_riesgo(d.texto) for d in a.dudas):
        rojo.append("En sus dudas pidió ayuda o mostró señales de abandono o malestar")
    nivel = "rojo" if rojo else "ambar" if ambar else "verde"
    return nivel, rojo + ambar


MAX_DUDAS_IA = 30


def _para_ia(alias: str, a: SemanaAlumno, nivel: str, motivos: list[str], hoy: date) -> dict:
    """Todo lo que ve la IA de un alumno: su aprendizaje, completo, pero sin identidad.
    - Sin alumno_id, nombre, email ni edad: alias temporal nuevo en cada informe.
    - Todo texto libre (dudas y respuestas) pasa por el filtro de datos personales.
    - Fechas convertidas a "hace N días"."""
    def hace(f: date | None):
        return (hoy - f).days if f else None

    dudas = sorted(a.dudas, key=lambda d: d.fecha or date.min, reverse=True)[:MAX_DUDAS_IA]
    return {
        "alias": alias,
        "perfil": {"nivel_inicial": a.nivel_inicial, "objetivo": a.objetivo},
        "progreso_curso_pct": a.progreso_curso_pct,
        "modulo_actual": a.modulo_actual,
        "actividad": {
            "dias_activos_semana": a.dias_activos, "dias_desde_ultima_actividad": hace(a.ultima_actividad),
            "sesiones": a.sesiones, "minutos_estudio": a.minutos_estudio,
            "videos_completados": a.videos_completados, "fragmentos_vistos": a.fragmentos_vistos,
            "saltos_video": a.saltos_video, "secciones_terminadas": a.secciones_terminadas,
            "visto_medio_pct": a.visto_medio_pct, "salta_y_falla": a.salta_y_falla,
            "tests_previos_aprobados": a.tests_previos_aprobados,
            "opcionales_saltados": a.opcionales_saltados,
        },
        "resultados": {
            "aciertos": a.aciertos, "fallos": a.fallos,
            "aciertos_por_concepto": a.aciertos_por_concepto, "fallos_por_concepto": a.fallos_por_concepto,
            "notas_retos": a.notas_retos,
            "retos": [{"video": r.video, "nota": r.nota, "criterios_no_cumplidos": r.criterios_no_cumplidos}
                      for r in a.retos],
            "tarjetas_4g": {"repasadas": a.tarjetas_repasadas, "acertadas": a.tarjetas_acertadas},
        },
        "conceptos_con_dudas": a.conceptos_dudas,
        "dudas": [{
            "texto": privacidad.filtrar(d.texto).texto[:400],
            "concepto": d.concepto, "tipo": d.tipo, "video": d.video,
            "respuesta_del_profesor_ia": privacidad.filtrar(d.respuesta_ia).texto[:300] if d.respuesta_ia else "",
            "hace_dias": hace(d.fecha),
        } for d in dudas],
        "total_dudas_semana": len(a.dudas),
        "alerta": nivel, "motivos_alerta": motivos,
    }


def unir_conceptos(conceptos: list[dict], maximo: int = 5) -> list[dict]:
    """Reduce: los conceptos de todos los lotes, sin repetir, por en cuántos lotes aparecen."""
    veces = Counter(c["concepto"].strip().lower() for c in conceptos)
    primero = {}
    for c in conceptos:
        primero.setdefault(c["concepto"].strip().lower(), c)
    return [primero[k] | {"lotes": n} for k, n in veces.most_common(maximo)]


async def resumen_del_grupo(resumenes: list[str], conceptos: list[dict], fichas: list[dict],
                            ) -> tuple[SalidaGrupo, list[cliente.RespuestaIA]]:
    """Reduce con IA: un único resumen a partir de los de cada lote. Con un lote, vale el suyo."""
    if len(resumenes) <= 1:
        return SalidaGrupo(resumen_grupo=resumenes[0] if resumenes else ""), []
    n = Counter(f["alerta"] for f in fichas)
    datos = {"alumnos": len(fichas), "rojo": n["rojo"], "ambar": n["ambar"], "verde": n["verde"],
             "conceptos_que_cuestan": conceptos, "resumenes_por_lote": resumenes}
    try:
        return await cliente.completar_json(
            cargar("analizador_grupo"),
            [{"role": "user", "content": "DATOS DEL GRUPO:\n" + json.dumps(datos, ensure_ascii=False)}],
            SalidaGrupo, simulador=lambda _m: _simular_grupo(datos))
    except cliente.ErrorIA as e:
        log.warning("analizador: el resumen del grupo ha fallado, se usan los de los lotes: %s", e)
        return SalidaGrupo(resumen_grupo=" ".join(resumenes)[:900]), []


# ---------- Datos de la semana desde la memoria de la red ----------

def construir_semana(alumno_id: str, hoy: date | None = None) -> SemanaAlumno:
    """Toda la semana de un alumno a partir de ia_consulta, ia_intento e ia_evento."""
    hoy = hoy or date.today()
    desde = time.mktime((hoy - timedelta(days=7)).timetuple())
    dia = lambda ts: datetime.fromtimestamp(ts).date()  # noqa: E731

    def titulo(video_id: str) -> str:
        try:
            return catalogo.video(video_id)["titulo"]
        except catalogo.NoEncontrado:
            return video_id

    consultas = almacen.consultas_desde(desde, alumno_id)
    intentos = almacen.intentos_desde(desde, alumno_id)
    eventos = almacen.eventos_desde(desde, alumno_id)
    ultima = almacen.ultima_actividad(alumno_id)
    respuestas = [e for e in eventos if e["tipo"] == "respuesta_fragmento"]
    aciertos = Counter(titulo(e["video_id"]) for e in respuestas if e["valor"] >= 1)
    fallos = Counter(titulo(e["video_id"]) for e in respuestas if e["valor"] < 1)
    tarjetas = [e for e in eventos if e["tipo"] == "tarjeta"]
    videos_vistos = {e["video_id"] for e in eventos if e["tipo"] == "video_completado"}
    # Cuánto ve de verdad: cada sección que deja atrás manda la parte que vio (fragmento_visto) y,
    # si adelantó, la parte que se saltó (salto_video). Saltar y fallar no es lo mismo que saltar
    # algo que ya se sabe: por eso se cruzan los saltos con las preguntas de esa misma sección.
    vistos = [e for e in eventos if e["tipo"] == "fragmento_visto"]
    saltados = {e["fragmento_id"] for e in eventos if e["tipo"] == "salto_video" and e["fragmento_id"]}
    fallados = {e["fragmento_id"] for e in respuestas if e["valor"] < 1}
    modulos = [catalogo.video(v)["modulo_id"] for v in videos_vistos | {e["video_id"] for e in eventos}
               if _existe(v)]
    return SemanaAlumno(
        alumno_id=alumno_id,
        modulo_actual=max(modulos, default=1),
        dias_activos=len({dia(r["momento"]) for r in consultas + intentos + eventos}),
        ultima_actividad=dia(ultima) if ultima else None,
        videos_completados=len(videos_vistos),
        fragmentos_vistos=len(respuestas),
        saltos_video=sum(e["tipo"] == "salto_video" for e in eventos),
        secciones_terminadas=sum(e["valor"] >= 0.75 for e in vistos),
        visto_medio_pct=round(100 * sum(e["valor"] for e in vistos) / len(vistos)) if vistos else None,
        salta_y_falla=len(saltados & fallados),
        tests_previos_aprobados=sum(e["tipo"] == "test_previo" and e["valor"] >= 1 for e in eventos),
        aciertos=sum(aciertos.values()), fallos=sum(fallos.values()),
        aciertos_por_concepto=dict(aciertos), fallos_por_concepto=dict(fallos),
        notas_retos=[i["nota"] for i in intentos],
        retos=[RetoSemana(video=titulo(i["video_id"]), nota=i["nota"],
                          criterios_no_cumplidos=[c["criterio"] for c in i["criterios"] if not c["cumplido"]])
               for i in intentos],
        tarjetas_repasadas=len(tarjetas), tarjetas_acertadas=sum(e["valor"] >= 1 for e in tarjetas),
        conceptos_dudas=sorted({c["concepto"] for c in consultas if c["concepto"] not in ("", "ninguno")}),
        dudas=[Duda(texto=c["duda"], concepto=c["concepto"], tipo=c["tipo"], video=titulo(c["video_id"]),
                    respuesta_ia=c["respuesta"][:2000], fecha=dia(c["momento"])) for c in consultas][-100:],
    )


def _existe(video_id: str) -> bool:
    try:
        catalogo.video(video_id)
        return True
    except catalogo.NoEncontrado:
        return False


async def informe(alumnos: list[SemanaAlumno], hoy: date | None = None, curso_id: str | None = None) -> dict:
    hoy = hoy or date.today()
    fichas: list[dict] = []
    conceptos: list[dict] = []
    todas: list[cliente.RespuestaIA] = []
    resumenes: list[str] = []
    enviado_ia: list[dict] = []  # transparencia para el tutor: exactamente lo que vio la IA
    alias_de: dict[str, str] = {}  # alias -> alumno_id, solo para el panel del tutor (nunca va a la IA)
    degradado = False  # algún lote sin texto de la IA: el router no lo guarda en caché

    for inicio in range(0, len(alumnos), TAM_LOTE):
        lote = alumnos[inicio:inicio + TAM_LOTE]
        alias_a_alumno: dict[str, SemanaAlumno] = {}
        calculadas: dict[str, tuple[str, list[str]]] = {}
        datos = []
        # Alias únicos en todo el informe: «A1» no puede ser dos alumnos en el resumen del grupo
        for i, a in enumerate(lote, inicio + 1):
            alias = f"A{i}"
            alias_a_alumno[alias] = a
            alias_de[alias] = a.alumno_id
            calculadas[alias] = alertas(a, hoy)
            datos.append(_para_ia(alias, a, *calculadas[alias], hoy))
        enviado_ia += datos

        try:
            salida, respuestas = await cliente.completar_json(
                cargar("analizador"),
                [{"role": "user", "content": "DATOS DE LA SEMANA:\n" + json.dumps(datos, ensure_ascii=False)}],
                SalidaAnalizador,
                simulador=lambda _m, datos=datos: _simular(datos),
                validar=lambda s, esperados=sorted(alias_a_alumno): [] if sorted(f.alias for f in s.fichas) == esperados
                    else [f"debe haber una ficha por alias: {', '.join(esperados)}"],
            )
            todas += respuestas
            textos = {f.alias: f for f in salida.fichas}
            conceptos += [c.model_dump() for c in salida.conceptos_problematicos]
            resumenes.append(salida.resumen_grupo)
        except cliente.ErrorIA as e:
            log.warning("analizador: la IA ha fallado, se usa el plan B: %s", e)
            textos = {}  # sin IA, las fichas siguen teniendo métricas y alertas
            degradado = True

        for alias, a in alias_a_alumno.items():
            nivel, motivos = calculadas[alias]
            texto = textos.get(alias)
            fichas.append({
                "alumno_id": a.alumno_id,  # se re-identifica aquí, en nuestro servidor
                "alias": alias,
                "alerta": nivel,
                "motivos": motivos,
                "resumen": texto.resumen if texto else "",
                "dificultades": texto.dificultades if texto else "",
                "accion_tutor": texto.accion_tutor if texto else "",
                "metricas": {"modulo_actual": a.modulo_actual, "videos_completados": a.videos_completados,
                             "aciertos": a.aciertos, "fallos": a.fallos, "dias_activos": a.dias_activos,
                             "notas_retos": a.notas_retos, "visto_medio_pct": a.visto_medio_pct,
                             "saltos_video": a.saltos_video, "salta_y_falla": a.salta_y_falla,
                             "tests_previos_aprobados": a.tests_previos_aprobados},
            })

    orden = {"rojo": 0, "ambar": 1, "verde": 2}
    fichas.sort(key=lambda f: orden[f["alerta"]])
    unidos = unir_conceptos(conceptos)
    grupo, respuestas_grupo = await resumen_del_grupo(resumenes, unidos, fichas)
    todas += respuestas_grupo
    contenido, respuestas_contenido = await contenido_que_cuesta(curso_id)
    todas += respuestas_contenido
    return {
        "semana": hoy.isoformat(),
        "fichas": fichas,
        "conceptos_problematicos": unidos,
        "resumen_grupo": grupo.resumen_grupo,
        "prioridades": grupo.prioridades,
        "contenido": contenido,
        "enviado_ia": enviado_ia,
        "alias": alias_de,
        "degradado": degradado,
        "metricas": cliente.metricas(todas),
    }


def _simular(datos: list[dict]) -> str:
    return json.dumps({
        "fichas": [{"alias": d["alias"],
                    "resumen": f"[SIMULADO] Va por el módulo {d['modulo_actual']} con "
                               f"{d['resultados']['aciertos']} aciertos y {d['resultados']['fallos']} fallos.",
                    "dificultades": "[SIMULADO] " + ", ".join(d["conceptos_con_dudas"][:3]),
                    "accion_tutor": "[SIMULADO] Escribirle para ver cómo va."} for d in datos],
        "conceptos_problematicos": [],
        "resumen_grupo": "[SIMULADO] Resumen del lote.",
    }, ensure_ascii=False)


def _simular_grupo(datos: dict) -> str:
    return json.dumps({"resumen_grupo": f"[SIMULADO] {datos['alumnos']} alumnos, {datos['rojo']} en rojo.",
                       "prioridades": ["[SIMULADO] Contactar con los alumnos en rojo."]}, ensure_ascii=False)


# ---------- Contenido que cuesta (para el creador del curso) ----------

MIN_RESPUESTAS = 5
MIN_DUDAS = 3
MIN_SALTOS = 3   # una sección que tres alumnos se saltan ya merece mirarse aunque nadie pregunte
MAX_FRAGMENTOS = 10
MAX_EJEMPLOS = 5
MIN_INTENTOS = 3


class FAQ(BaseModel):
    pregunta: str = Field(max_length=200)
    respuesta: str = Field(max_length=600)


class FragmentoAnalizado(BaseModel):
    fragmento_id: str
    diagnostico: str = Field(max_length=400)
    accion_creador: str = Field(max_length=300)
    faq: list[FAQ] = Field(default_factory=list, max_length=2)


class CriterioConfuso(BaseModel):
    video_id: str
    criterio: int = Field(ge=1)
    motivo: str = Field(max_length=300)


class SalidaContenido(BaseModel):
    fragmentos: list[FragmentoAnalizado] = Field(default_factory=list, max_length=MAX_FRAGMENTOS)
    criterios: list[CriterioConfuso] = Field(default_factory=list, max_length=10)
    resumen: str = Field(max_length=600)


def agregar_contenido(curso_id: str | None = None, dias: int = 7) -> dict:
    """Señales por fragmento y por criterio de mini reto. Todo código, sin IA."""
    desde = time.time() - dias * 86400
    videos = {v["id"]: v for v in catalogo.videos(curso_id)}
    frags = {f["id"]: (v, f) for v in videos.values() for f in v.get("fragmentos", [])}
    respuestas, fallos, saltos = Counter(), Counter(), Counter()
    visto: dict[str, list[float]] = defaultdict(list)
    for e in almacen.eventos_desde(desde):
        fid = e["fragmento_id"]
        if fid not in frags:
            continue
        if e["tipo"] == "respuesta_fragmento":
            respuestas[fid] += 1
            fallos[fid] += e["valor"] < 1
        elif e["tipo"] == "salto_video":
            saltos[fid] += 1
        elif e["tipo"] == "fragmento_visto":
            visto[fid].append(e["valor"])
    dudas: dict[str, list[dict]] = defaultdict(list)
    for c in almacen.consultas_desde(desde):
        if c["fragmento_id"] in frags and c["tipo"] == "duda_contenido":
            dudas[c["fragmento_id"]].append(c)

    filas = []
    for fid, (v, f) in frags.items():
        n, d = respuestas[fid], len(dudas[fid])
        if n < MIN_RESPUESTAS and d < MIN_DUDAS and saltos[fid] < MIN_SALTOS:
            continue
        tasa = fallos[fid] / n if n else 0.0
        filas.append({
            "fragmento_id": fid, "video_id": v["id"], "video": v["titulo"], "fragmento": f["titulo"],
            "resumen": f.get("resumen", ""),
            "pregunta_del_creador": (f.get("pregunta") or {}).get("enunciado", ""),
            "respondieron": n, "fallo_pct": round(100 * tasa), "dudas": d,
            "conceptos_dudas": [k for k, _ in Counter(x["concepto"] for x in dudas[fid]).most_common(3)],
            "ejemplos_dudas": [privacidad.filtrar(x["duda"]).texto[:200] for x in dudas[fid][-MAX_EJEMPLOS:]],
            "saltos": saltos[fid],
            "visto_medio_pct": round(100 * sum(visto[fid]) / len(visto[fid])) if visto[fid] else None,
            "_puntos": tasa * min(n, 30) + d + 0.5 * saltos[fid],
        })
    filas.sort(key=lambda x: -x["_puntos"])
    for x in filas:
        del x["_puntos"]

    criterios = []
    por_video: dict[str, list[dict]] = defaultdict(list)
    for i in almacen.intentos_desde(desde):
        if i["video_id"] in videos:
            por_video[i["video_id"]].append(i)
    for vid, intentos in por_video.items():
        if len(intentos) < MIN_INTENTOS:
            continue
        reto = videos[vid].get("mini_reto") or {}
        for n_criterio, texto in enumerate(reto.get("criterios", []), 1):
            no = sum(1 for i in intentos for c in i["criterios"] if c["criterio"] == texto and not c["cumplido"])
            criterios.append({"video_id": vid, "criterio": n_criterio, "texto": texto,
                              "intentos": len(intentos), "no_cumplen_pct": round(100 * no / len(intentos))})
    criterios.sort(key=lambda c: -c["no_cumplen_pct"])
    return {"fragmentos": filas[:MAX_FRAGMENTOS], "criterios": criterios[:10], "dias": dias}


def _validar_contenido(s: SalidaContenido, datos: dict) -> list[str]:
    fids = {f["fragmento_id"] for f in datos["fragmentos"]}
    vids = {c["video_id"] for c in datos["criterios"]}
    errores = []
    if malos := sorted({f.fragmento_id for f in s.fragmentos} - fids):
        errores.append(f"estos fragmento_id no estaban en los datos: {malos}")
    if malos := sorted({c.video_id for c in s.criterios} - vids):
        errores.append(f"estos video_id no estaban en los datos: {malos}")
    return errores


async def contenido_que_cuesta(curso_id: str | None = None, dias: int = 7,
                              ) -> tuple[dict, list[cliente.RespuestaIA]]:
    """Fragmentos que más cuestan esta semana y FAQ en borrador. Si la IA falla, quedan los números."""
    datos = agregar_contenido(curso_id, dias)
    vacio = {"datos": datos, "fragmentos": [], "criterios": []}
    if not datos["fragmentos"] and not datos["criterios"]:
        return vacio | {"resumen": f"Aún no hay datos suficientes (mínimo {MIN_RESPUESTAS} respuestas o "
                                   f"{MIN_DUDAS} dudas por fragmento)."}, []
    try:
        salida, respuestas = await cliente.completar_json(
            cargar("analizador_contenido"),
            [{"role": "user", "content": "DATOS DE LA SEMANA:\n" + json.dumps(datos, ensure_ascii=False)}],
            SalidaContenido,
            simulador=lambda _m: _simular_contenido(datos),
            validar=lambda s: _validar_contenido(s, datos),
        )
    except cliente.ErrorIA as e:
        log.warning("analizador: el análisis del contenido ha fallado, quedan los números: %s", e)
        return vacio | {"resumen": "La IA no ha podido interpretar los datos; quedan los números."}, []
    return {"datos": datos, **salida.model_dump()}, respuestas


def contenido_markdown(resultado: dict, curso: str) -> str:
    lineas = [f"# Análisis de contenido · {curso}", "",
              resultado["resumen"], "",
              "> Las FAQ son **borradores de la IA**. Solo llegan al alumno si el creador las revisa y las "
              "copia a `\"faq\"` en `datos/contenido/<video>.json`.", ""]
    datos = {f["fragmento_id"]: f for f in resultado["datos"]["fragmentos"]}
    for f in resultado["fragmentos"]:
        d = datos.get(f["fragmento_id"], {})
        lineas += [f"## {f['fragmento_id']} · {d.get('video', '')} › {d.get('fragmento', '')}",
                   f"Fallo {d.get('fallo_pct', 0)} % de {d.get('respondieron', 0)} · {d.get('dudas', 0)} dudas · "
                   f"{d.get('saltos', 0)} saltos", "",
                   f"- **Diagnóstico:** {f['diagnostico']}", f"- **Qué revisar:** {f['accion_creador']}"]
        for q in f["faq"]:
            lineas.append(f"- **FAQ (borrador):** {q['pregunta']} → {q['respuesta']}")
        lineas.append("")
    if resultado["criterios"]:
        lineas.append("## Criterios de mini retos")
        lineas += [f"- {c['video_id']} criterio {c['criterio']}: {c['motivo']}" for c in resultado["criterios"]]
    return "\n".join(lineas) + "\n"


def _simular_contenido(datos: dict) -> str:
    return json.dumps({
        "fragmentos": [{"fragmento_id": f["fragmento_id"],
                        "diagnostico": f"[SIMULADO] Falla el {f['fallo_pct']} % y hay {f['dudas']} dudas.",
                        "accion_creador": "[SIMULADO] Revisar el fragmento.", "faq": []}
                       for f in datos["fragmentos"][:3]],
        "criterios": [],
        "resumen": "[SIMULADO] Análisis de prueba.",
    }, ensure_ascii=False)


# ---------- Lectura de las gráficas del panel del tutor ----------

MIN_RESPUESTAS_PANEL = 5   # con menos respuestas en total no se llama a la IA: no hay nada que leer


class LecturaGrafica(BaseModel):
    grafica: Literal["retencion", "fallo", "actividad"]
    texto: str = Field(max_length=300)
    ref: str | None = None   # sección (v01-f2) o vídeo (v01) de los datos al que se refiere


class SalidaPanel(BaseModel):
    lecturas: list[LecturaGrafica] = Field(max_length=3)
    acciones: list[str] = Field(max_length=3)
    resumen: str = Field(max_length=400)

    @field_validator("acciones")
    @classmethod
    def _acciones_cortas(cls, v):
        if any(len(a) > 200 for a in v):
            raise ValueError("cada acción, 200 caracteres como mucho")
        return v


def _porcentajes(datos) -> set[int]:
    """Todos los porcentajes que aparecen en los datos (claves terminadas en _pct)."""
    encontrados: set[int] = set()
    if isinstance(datos, dict):
        for k, v in datos.items():
            if k.endswith("_pct") and isinstance(v, (int, float)):
                encontrados.add(round(v))
            else:
                encontrados |= _porcentajes(v)
    elif isinstance(datos, list):
        for x in datos:
            encontrados |= _porcentajes(x)
    return encontrados


def _validar_panel(s: SalidaPanel, datos: dict) -> list[str]:
    refs = {x["ref"] for x in datos["retencion_menor"] + datos["fallo_mayor"]}
    validos = _porcentajes(datos)
    errores = []
    if malas := sorted({lectura.ref for lectura in s.lecturas if lectura.ref} - refs):
        errores.append(f"estas ref no estaban en los datos: {malas}")
    textos = [lectura.texto for lectura in s.lecturas] + s.acciones + [s.resumen]
    citados = {int(n) for t in textos for n in re.findall(r"(\d+)\s?%", t)}
    if inventados := sorted(n for n in citados if not any(abs(n - v) <= 1 for v in validos)):
        errores.append(f"estos porcentajes no están en los datos: {inventados}")
    return errores


def _panel_por_reglas(datos: dict) -> dict:
    """Plan B sin IA: las mismas tres gráficas, leídas por código."""
    lecturas, acciones = [], []
    if r := datos["retencion_menor"]:
        s = r[0]
        lecturas.append({"grafica": "retencion", "ref": s["ref"],
                         "texto": f"«{s['seccion']}» ({s['video']}) es la sección que menos se ve: "
                                  f"{s['visto_medio_pct']} % de media y {s['saltos']} saltos."})
        acciones.append(f"Revisar la sección «{s['seccion']}»: acortarla o añadir una pregunta antes.")
    if f := datos["fallo_mayor"]:
        v = f[0]
        lecturas.append({"grafica": "fallo", "ref": v["ref"],
                         "texto": f"«{v['video']}» es el vídeo que más se falla: {v['fallo_pct']} % "
                                  f"de {v['respondieron']} respuestas."})
        acciones.append(f"Repasar en la tutoría lo de «{v['video']}».")
    a = datos["actividad"]
    ahora, antes = a["alumno_dias_activos_ultimos_7"], a["alumno_dias_activos_7_anteriores"]
    tendencia = "sube" if ahora > antes else "baja" if ahora < antes else "se mantiene"
    lecturas.append({"grafica": "actividad", "ref": None,
                     "texto": f"La actividad {tendencia}: {ahora} días de estudio esta semana frente a {antes} "
                              f"la anterior, y {a['dudas_ultimos_7_dias']} dudas."})
    if datos["alertas"].get("rojo"):
        acciones.insert(0, f"Contactar con los {datos['alertas']['rojo']} alumnos en rojo.")
    resumen = ("Aún hay pocos datos para sacar conclusiones." if datos["respuestas_total"] < MIN_RESPUESTAS_PANEL
               else "Lectura automática de las gráficas.")
    return {"lecturas": lecturas[:3], "acciones": acciones[:3], "resumen": resumen}


def _simular_panel(datos: dict) -> str:
    r = _panel_por_reglas(datos)
    r["resumen"] = "[SIMULADO] " + r["resumen"]
    return json.dumps(r, ensure_ascii=False)


async def lectura_panel(datos: dict) -> dict:
    """`datos` es analitica.para_ia(): ya agregado y sin ningún id de alumno."""
    base = {"enviado_ia": datos, "generado": date.today().isoformat()}
    if datos["respuestas_total"] < MIN_RESPUESTAS_PANEL:
        return base | _panel_por_reglas(datos) | {"origen": "reglas", "enviado_ia": None}
    try:
        salida, _ = await cliente.completar_json(
            cargar("analizador_panel"),
            [{"role": "user", "content": "DATOS DE LAS GRÁFICAS:\n" + json.dumps(datos, ensure_ascii=False)}],
            SalidaPanel,
            simulador=lambda _m: _simular_panel(datos),
            validar=lambda s: _validar_panel(s, datos),
        )
    except cliente.ErrorIA as e:
        log.warning("analizador: la lectura del panel ha fallado, quedan las reglas: %s", e)
        return base | _panel_por_reglas(datos) | {"origen": "reglas"}
    return base | salida.model_dump() | {"origen": "ia"}

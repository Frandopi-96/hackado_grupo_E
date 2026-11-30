"""Analítica del curso para el tutor: cifras y series para las gráficas del panel (HU8).

Es código, sin IA: se calcula al momento y no cuesta nada. El Analizador (IA) interpreta estos
mismos datos en el informe semanal; aquí solo se cuentan.

Del grupo, todo va agregado (por día, por vídeo, por sección o por concepto). Con `alumno_id`, el
tutor ve los datos de un alumno concreto: es su trabajo, y esto no pasa por la IA.
"""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from . import almacen, catalogo
from .agentes import analizador


def _media_pct(valores: list[float]) -> int | None:
    return round(100 * sum(valores) / len(valores)) if valores else None


def calcular(hoy: date | None = None, dias: int = 14, alumno_id: str | None = None) -> dict:
    """Todo el grupo o, con `alumno_id`, un solo alumno (con su ficha calculada por código)."""
    hoy = hoy or date.today()
    desde = time.mktime((hoy - timedelta(days=dias - 1)).timetuple())
    semana = time.mktime((hoy - timedelta(days=6)).timetuple())
    dia = lambda ts: datetime.fromtimestamp(ts).date()  # noqa: E731

    eventos = almacen.eventos_desde(desde, alumno_id)
    consultas = almacen.consultas_desde(desde, alumno_id)
    intentos = almacen.intentos_desde(desde, alumno_id)

    # Actividad diaria: alumnos distintos con actividad y dudas al Profesor
    activos: dict[date, set] = defaultdict(set)
    for r in eventos + consultas + intentos:
        activos[dia(r["momento"])].add(r["alumno_id"])
    dudas_dia = Counter(dia(c["momento"]) for c in consultas)
    diario = [{"dia": (hoy - timedelta(days=dias - 1 - i)).isoformat(),
               "activos": len(activos[hoy - timedelta(days=dias - 1 - i)]),
               "dudas": dudas_dia[hoy - timedelta(days=dias - 1 - i)]} for i in range(dias)]

    # Por vídeo y por sección
    por_frag: dict[str, dict] = defaultdict(lambda: {"respondieron": 0, "fallos": 0, "saltos": 0, "visto": [], "dudas": 0})
    for e in eventos:
        f = por_frag[e["fragmento_id"]]
        if e["tipo"] == "respuesta_fragmento":
            f["respondieron"] += 1
            f["fallos"] += e["valor"] < 1
        elif e["tipo"] == "salto_video":
            f["saltos"] += 1
        elif e["tipo"] == "fragmento_visto":
            f["visto"].append(e["valor"])
    for c in consultas:
        if c["fragmento_id"]:
            por_frag[c["fragmento_id"]]["dudas"] += 1
    notas = defaultdict(list)
    for i in intentos:
        notas[i["video_id"]].append(i["nota"])
    tests = Counter(e["video_id"] for e in eventos if e["tipo"] == "test_previo" and e["valor"] >= 1)

    videos = []
    for v in catalogo.videos():
        secciones = []
        for f in v.get("fragmentos", []):
            d = por_frag.get(f["id"], {"respondieron": 0, "fallos": 0, "saltos": 0, "visto": [], "dudas": 0})
            secciones.append({"id": f["id"], "titulo": f["titulo"], "visto_medio_pct": _media_pct(d["visto"]),
                              "vieron": len(d["visto"]), "saltos": d["saltos"], "dudas": d["dudas"],
                              "respondieron": d["respondieron"],
                              "fallo_pct": round(100 * d["fallos"] / d["respondieron"]) if d["respondieron"] else None})
        respondieron = sum(s["respondieron"] for s in secciones)
        fallos = sum(por_frag[s["id"]]["fallos"] for s in secciones if s["id"] in por_frag)
        vistos = [x for s in secciones for x in por_frag[s["id"]]["visto"]] if any(s["vieron"] for s in secciones) else []
        videos.append({
            "id": v["id"], "titulo": v["titulo"], "modulo": v["modulo_titulo"],
            "respondieron": respondieron,
            "fallo_pct": round(100 * fallos / respondieron) if respondieron else None,
            "visto_medio_pct": _media_pct(vistos),
            "saltos": sum(s["saltos"] for s in secciones), "dudas": sum(s["dudas"] for s in secciones),
            "nota_media_reto": round(sum(notas[v["id"]]) / len(notas[v["id"]]), 1) if notas[v["id"]] else None,
            "tests_previos_aprobados": tests[v["id"]],
            "secciones": secciones,
        })

    # Alertas (las mismas reglas de código que usa el informe, sin llamar a la IA)
    niveles = Counter()
    ficha = None
    for otro in ([alumno_id] if alumno_id else almacen.alumnos_conocidos()):
        semana_alumno = analizador.construir_semana(otro, hoy)
        nivel, motivos = analizador.alertas(semana_alumno, hoy)
        niveles[nivel] += 1
        if alumno_id:
            ficha = {"alerta": nivel, "motivos": motivos, "modulo_actual": semana_alumno.modulo_actual,
                     "videos_completados": semana_alumno.videos_completados, "dias_activos": semana_alumno.dias_activos,
                     "aciertos": semana_alumno.aciertos, "fallos": semana_alumno.fallos,
                     "visto_medio_pct": semana_alumno.visto_medio_pct, "saltos_video": semana_alumno.saltos_video,
                     "salta_y_falla": semana_alumno.salta_y_falla,
                     "tests_previos_aprobados": semana_alumno.tests_previos_aprobados,
                     "notas_retos": semana_alumno.notas_retos, "tarjetas_repasadas": semana_alumno.tarjetas_repasadas,
                     "dudas": [{"texto": d.texto, "concepto": d.concepto, "video": d.video} for d in semana_alumno.dudas][-10:]}

    de_la_semana = [e for e in eventos if e["momento"] >= semana]
    respuestas = [e for e in de_la_semana if e["tipo"] == "respuesta_fragmento"]
    vistos_semana = [e["valor"] for e in de_la_semana if e["tipo"] == "fragmento_visto"]
    conceptos = Counter(c["concepto"] for c in consultas if c["concepto"] not in ("", "ninguno"))
    return {
        "hoy": hoy.isoformat(),
        "kpis": {
            "alumnos": sum(niveles.values()),
            "activos_7d": len({r["alumno_id"] for r in de_la_semana} | {c["alumno_id"] for c in consultas if c["momento"] >= semana}),
            "aciertos_pct": _media_pct([1.0 if e["valor"] >= 1 else 0.0 for e in respuestas]),
            "visto_medio_pct": _media_pct(vistos_semana),
            "dudas_7d": sum(1 for c in consultas if c["momento"] >= semana),
            "nota_media_reto": round(sum(i["nota"] for i in intentos) / len(intentos), 1) if intentos else None,
            "gasto_ia_eur_7d": round(almacen.gasto_eur(semana), 4),
        },
        "alertas": {"rojo": niveles["rojo"], "ambar": niveles["ambar"], "verde": niveles["verde"]},
        "diario": diario,
        "videos": videos,
        "conceptos_dudas": [{"concepto": k, "dudas": n} for k, n in conceptos.most_common(8)],
        "ficha": ficha,
    }


# Mínimos para que una barra cuente en la lectura del Analizador (con menos, es ruido)
MIN_VIERON = 3
MIN_RESPONDIERON = 5


def para_ia(datos: dict) -> dict:
    """Lo que ve el Analizador de las gráficas del grupo: solo agregados, con ids del catálogo.
    Nunca la ficha de un alumno ni el gasto."""
    diario = datos["diario"]
    secciones = [{"ref": s["id"], "video": v["titulo"], "seccion": s["titulo"],
                  "visto_medio_pct": s["visto_medio_pct"], "saltos": s["saltos"], "vieron": s["vieron"]}
                 for v in datos["videos"] for s in v["secciones"]
                 if s["visto_medio_pct"] is not None and s["vieron"] >= MIN_VIERON]
    videos = [{"ref": v["id"], "video": v["titulo"], "fallo_pct": v["fallo_pct"], "respondieron": v["respondieron"]}
              for v in datos["videos"] if v["fallo_pct"] is not None and v["respondieron"] >= MIN_RESPONDIERON]
    return {
        "dias": len(diario),
        "kpis": {k: v for k, v in datos["kpis"].items() if k != "gasto_ia_eur_7d"},
        "alertas": datos["alertas"],
        "actividad": {"alumno_dias_activos_ultimos_7": sum(d["activos"] for d in diario[-7:]),
                      "alumno_dias_activos_7_anteriores": sum(d["activos"] for d in diario[-14:-7]),
                      "dudas_ultimos_7_dias": sum(d["dudas"] for d in diario[-7:])},
        "retencion_menor": sorted(secciones, key=lambda s: s["visto_medio_pct"])[:5],
        "fallo_mayor": sorted(videos, key=lambda v: -v["fallo_pct"])[:5],
        "conceptos_dudas": datos["conceptos_dudas"][:5],
        "respuestas_total": sum(v["respondieron"] for v in datos["videos"]),
    }

"""Alumnos de prueba para el panel del tutor y el Analizador, SIN llamar a la IA (0 €).

Crea 8 alumnos @ejemplo.com con perfiles distintos y su actividad de las dos últimas semanas
escrita directamente en la base de datos: secciones vistas y saltadas, respuestas, tests previos,
dudas al Profesor (con una respuesta de ejemplo), mini retos, retos de módulo y una alerta.
Así las gráficas, las fichas y la lectura del Analizador tienen algo que contar.

    docker compose exec backend python /ia/scripts/alumnos_analizador.py

Cada ejecución borra y vuelve a crear a estos 8 alumnos (y solo a ellos).
Contraseña de todos: demo-480-academy. Las dudas no tienen datos personales.
"""

import random
import sys
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "backend") if (RAIZ / "backend").exists() else "/app")

from argon2 import PasswordHasher  # noqa: E402

from app import evaluacion  # noqa: E402
from app.db import conectar, crear_tablas  # noqa: E402
from app.ia import almacen, catalogo  # noqa: E402

CLAVE = "demo-480-academy"
DIA = 86400

# nombre, email, nivel, vídeos vistos, % visto por sección, % de aciertos, días con actividad
# (hacia atrás desde hoy), retos de módulo aprobados, dudas (video, concepto, texto), alerta
ALUMNOS = [
    ("Irene", "irene@ejemplo.com", "otro_lenguaje", 8, 0.97, 0.92, [0, 1, 2, 4, 5, 7, 9], [1, 2],
     [("v07", "listas", "¿Qué diferencia hay entre append y extend?")], None),
    ("Hugo", "hugo@ejemplo.com", "algo", 5, 0.35, 0.40, [0, 2, 6], [1],
     [("v04", "condicionales", "No entiendo por qué no entra en el if"),
      ("v05", "condicionales", "¿Cuándo uso elif?")], None),
    ("Nerea", "nerea@ejemplo.com", "nunca", 5, 0.90, 0.76, [0, 1, 3, 5, 8], [1],
     [("v03", "tipos de datos", "¿Qué diferencia hay entre 7 y '7'?")], None),
    ("Óscar", "oscar@ejemplo.com", "algo", 2, 0.80, 0.60, [10, 12], [],
     [], None),
    ("Carla", "carla@ejemplo.com", "nunca", 6, 0.85, 0.55, [0, 1, 2, 3, 6], [1],
     [("v06", "bucle for", "¿Para qué sirve range en un for?"),
      ("v06", "bucle for", "No me sale el bucle que suma los números"),
      ("v06", "bucle for", "¿Qué es la variable del for?"),
      ("v06", "indentación", "Me da IndentationError dentro del for")], None),
    ("Iván", "ivan@ejemplo.com", "otro_lenguaje", 7, 0.40, 0.95, [0, 3, 6], [1, 2],
     [], None),
    ("Elena", "elena@ejemplo.com", "nunca", 3, 0.95, 0.45, [1, 4], [],
     [("v02", "indentación", "¿Cuántos espacios hay que poner?"),
      ("v03", "operadores", "No entiendo el operador //")], None),
    ("Jorge", "jorge@ejemplo.com", "nunca", 2, 0.30, 0.25, [5, 9], [],
     [("v02", "print", "Llevo días sin entender nada y creo que voy a dejar el curso")],
     "Señal de riesgo en una duda: quiere dejar el curso"),
]


def _momento(dias: list[int]) -> float:
    return time.time() - random.choice(dias) * DIA - random.randint(0, 6 * 3600)


def crear(conn, nombre, email, nivel, n_videos, visto, acierto, dias, retos, dudas, alerta) -> None:
    curso = catalogo.curso()
    videos = catalogo.videos(curso["id"])[:n_videos]
    viejo = conn.execute("SELECT id FROM alumno WHERE email = %s", (email,)).fetchone()
    if viejo:
        almacen.borrar_alumno(str(viejo["id"]))
        conn.execute("DELETE FROM alumno WHERE id = %s", (viejo["id"],))
    aid = uuid.uuid4()
    conn.execute("""INSERT INTO alumno (id, nombre, apellidos, email, password_hash, es_menor)
                    VALUES (%s, %s, 'Prueba', %s, %s, false)""", (aid, nombre, email, PasswordHasher().hash(CLAVE)))
    conn.execute("""INSERT INTO perfil (alumno_id, nivel, intereses, objetivo, disponibilidad_min, por_empresa)
                    VALUES (%s, %s, ARRAY['datos'], 'empleo', 30, false)""", (aid, nivel))
    conn.execute("INSERT INTO inscripcion (alumno_id, curso_id) VALUES (%s, %s)", (aid, curso["id"]))
    a = str(aid)
    for v in videos:
        hace = random.choice(dias)
        conn.execute("""INSERT INTO video_completado (alumno_id, video_id, via, completado_en)
                        VALUES (%s, %s, 'video', now() - make_interval(days => %s))""", (aid, v["id"], hace))
        for f in v.get("fragmentos", []):
            parte = max(0.05, min(1.0, random.gauss(visto, 0.12)))
            eventos = [{"tipo": "fragmento_visto", "video_id": v["id"], "fragmento_id": f["id"], "valor": round(parte, 2)}]
            if parte < 0.6:
                eventos.append({"tipo": "salto_video", "video_id": v["id"], "fragmento_id": f["id"], "valor": round(1 - parte, 2)})
            if f.get("pregunta"):
                eventos.append({"tipo": "respuesta_fragmento", "video_id": v["id"], "fragmento_id": f["id"],
                                "valor": 1 if random.random() < acierto else 0})
            almacen.registrar_eventos(a, eventos)
        almacen.registrar_eventos(a, [{"tipo": "video_completado", "video_id": v["id"], "valor": 1}])
    for video_id, concepto, texto in dudas:
        frag = (catalogo.video(video_id).get("fragmentos") or [{"id": ""}])[0]["id"]
        cid = almacen.guardar_consulta(a, video_id, frag, texto,
                                       "Respuesta de ejemplo del profesor IA (datos de prueba).", "duda_contenido", concepto)
        if alerta:
            almacen.crear_alerta(a, "profesor", alerta, cid)
    for m in retos:
        modulo = next(x for x in curso["modulos"] if x["id"] == m)
        video = evaluacion.reto_de_modulo(modulo)
        nota = round(random.uniform(6.5, 10), 1)
        almacen.guardar_intento(a, video["id"], "(respuesta de prueba)",
                                [{"criterio": c, "cumplido": True, "evidencia": "", "comentario": ""}
                                 for c in video["mini_reto"]["criterios"]], nota)
        conn.execute("INSERT INTO reto_modulo (alumno_id, curso_id, modulo_id, nota) VALUES (%s, %s, %s, %s)",
                     (aid, curso["id"], m, nota))
    if acierto < 0.5 and videos:   # un mini reto suspendido, para los criterios que cuestan
        modulo = curso["modulos"][0]
        video = evaluacion.reto_de_modulo(modulo)
        almacen.guardar_intento(a, video["id"], "(respuesta de prueba)",
                                [{"criterio": c, "cumplido": i == 0, "evidencia": "", "comentario": ""}
                                 for i, c in enumerate(video["mini_reto"]["criterios"])], 3.3)
    # Repartir lo de la IA en los días con actividad
    for tabla in ("ia_evento", "ia_consulta", "ia_intento", "ia_alerta"):
        for r in almacen._sql(f"SELECT id FROM {tabla} WHERE alumno_id = ?", (a,)):
            almacen._sql(f"UPDATE {tabla} SET momento = ? WHERE id = ?", (_momento(dias), r["id"]))
    print(f"{nombre:6} <{email}> · {len(videos)} vídeos · visto ~{int(visto * 100)} % · "
          f"aciertos ~{int(acierto * 100)} % · {len(dudas)} dudas · retos {retos}")


def main() -> None:
    random.seed(480)
    crear_tablas()
    evaluacion.asegurar_tablas()
    with conectar() as conn:
        for datos in ALUMNOS:
            crear(conn, *datos)
    print(f"\n{len(ALUMNOS)} alumnos de prueba listos. Contraseña: {CLAVE}")


if __name__ == "__main__":
    main()

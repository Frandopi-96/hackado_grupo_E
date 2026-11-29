"""Proceso offline: videos.json -> transcripciones -> Recortador -> + contenido del creador -> catalogo.json

Se ejecuta una vez (o cuando cambie un vídeo). Nunca por alumno.

    cd backend
    uv run python ../scripts/procesar_catalogo.py                    # todo lo que falte
    uv run python ../scripts/procesar_catalogo.py --solo v03 v04     # algunos vídeos
    uv run python ../scripts/procesar_catalogo.py --forzar           # rehacer el Recortador
    uv run python ../scripts/procesar_catalogo.py --descargar-audio  # bajar audio (Whisper)
    uv run python ../scripts/procesar_catalogo.py --descargar-audio --solo-transcribir --whisper-local
    uv run python ../scripts/procesar_catalogo.py --forzar --tope-eur 0.25    # para si se pasa del tope

Coste aproximado con DeepSeek V4 Flash: menos de 0,015 € por vídeo en el Recortador.

Pasos por vídeo:
1. Transcripción (se guarda en datos/transcripciones/<id>.json):
   - origen "youtube": subtítulos de datos/subtitulos/<youtube_id>.vtt
   - origen "audio": audio de datos/audio/<youtube_id>.m4a con Whisper (Scaleway o local)
     o, con --whisper-local, con faster-whisper en este equipo (gratis).
     Si no hay audio todavía, usa los subtítulos y lo marca como provisional.
2. Recortador (se guarda en datos/recortador/<id>.json): fragmentos con título y resumen,
   resumen, conceptos y nivel del vídeo. La IA decide dónde se pausa el vídeo.
3. Informe de revisión humana de los cortes en datos/revision/<id>.md.
4. Monta datos/catalogo.json (sin transcripciones, para que pese poco en el móvil) uniendo lo
   anterior con el contenido que escribe el creador del curso en datos/contenido/<id>.json:
   preguntas, test previo, tarjetas y mini reto. La IA no los genera (ver app/ia/contenido.py).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import tempfile
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))
# Se ejecuta en local (necesita el audio y escribe datos/): el registro de llamadas va a un
# SQLite temporal y no necesita PostgreSQL.
os.environ.setdefault("IA_BD", str(Path(tempfile.mkdtemp()) / "catalogo.sqlite"))

from app.ia import config  # noqa: E402
from app.ia import contenido  # noqa: E402
from app.ia.agentes import recortador, transcriptor  # noqa: E402

DATOS = RAIZ / "datos"
IA_REAL = ("scaleway",)
# Una sola transcripción a la vez: Whisper en local usa toda la CPU y bastante RAM.
_TURNO_TRANSCRIPCION = asyncio.Semaphore(1)


def leer(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf-8"))


def escribir(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def descargar_audio(youtube_id: str) -> Path | None:
    destino = DATOS / "audio" / f"{youtube_id}.m4a"
    if destino.exists():
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    print(f"   descargando audio de {youtube_id}…")
    # certifi: en macOS el Python del sistema no trae certificados y yt-dlp falla por SSL
    certs = subprocess.run(["uvx", "--from", "certifi", "python", "-c", "import certifi;print(certifi.where())"],
                           capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["uvx", "--python", "3.12", "--with", "certifi", "yt-dlp", "-f", "bestaudio[ext=m4a]",
                        "-o", str(destino), f"https://www.youtube.com/watch?v={youtube_id}"],
                       capture_output=True, text=True, env={**os.environ, "SSL_CERT_FILE": certs})
    return destino if r.returncode == 0 and destino.exists() else None


SIN_AUDIO = False  # --sin-audio: no transcribir audio, usar los subtítulos aunque haya audio
WHISPER_LOCAL = False  # --whisper-local: faster-whisper en este equipo en vez de Scaleway
TOPE_EUR: float | None = None  # --tope-eur: no lanzar más vídeos al Recortador si se supera
_gastado_eur = 0.0


async def transcribir(v: dict, con_audio: bool) -> dict:
    ruta = DATOS / "transcripciones" / f"{v['id']}.json"
    if ruta.exists():
        actual = leer(ruta)
        # Rehacer si era provisional y ahora podemos hacerlo con Whisper
        hay_audio = not SIN_AUDIO and (con_audio or (DATOS / "audio" / f"{v['youtube_id']}.m4a").exists())
        if not (actual["origen"] == "youtube_provisional" and hay_audio and (config.modo() in IA_REAL or WHISPER_LOCAL)):
            return actual

    vtt = DATOS / "subtitulos" / f"{v['youtube_id']}.vtt"
    if v["transcripcion"] == "audio":
        audio = await asyncio.to_thread(descargar_audio, v["youtube_id"]) if con_audio else DATOS / "audio" / f"{v['youtube_id']}.m4a"
        if audio and audio.exists() and (config.modo() in IA_REAL or WHISPER_LOCAL):
            print(f"   transcribiendo con {'whisper ' + config.WHISPER_LOCAL + ' (local)' if WHISPER_LOCAL else config.modelo('transcripcion')}…")
            try:
                async with _TURNO_TRANSCRIPCION:
                    origen, segmentos = await asyncio.to_thread(transcriptor.transcribir_audio, audio, v["id"],
                                                                WHISPER_LOCAL)
                doc = transcriptor.documento(v["id"], origen, segmentos)
                escribir(ruta, doc)
                return doc
            except Exception as e:  # noqa: BLE001 — sin Whisper seguimos con los subtítulos
                print(f"   ✖ Whisper falló ({str(e)[:80]})")
        print("   (uso subtítulos de YouTube como transcripción provisional)")
        doc = transcriptor.documento(v["id"], "youtube_provisional", transcriptor.desde_vtt(vtt))
    else:
        doc = transcriptor.documento(v["id"], "youtube", transcriptor.desde_vtt(vtt))
    escribir(ruta, doc)
    return doc


def informe_revision(v: dict, r: dict) -> str:
    """Lo que generó la IA, para que una persona lo lea: cortes y resúmenes."""
    lineas = [f"# Revisión · {v['id']} · {v['titulo']}", "",
              "Comprueba que los cortes caen donde cambia el tema y que los resúmenes son correctos. "
              "Marcar `\"revisado\": true` en `datos/recortador/" + v["id"] + ".json` cuando esté comprobado.", "",
              f"**Resumen:** {r['resumen']}", "", f"**Conceptos:** {', '.join(r['conceptos'])} · **Nivel:** {r['nivel']}", "",
              "## Fragmentos (las preguntas las escribe el creador en `datos/contenido/" + v["id"] + ".json`)"]
    for f in r["fragmentos"]:
        lineas += ["", f"### {f['id']} · {f['inicio_s'] // 60}:{f['inicio_s'] % 60:02d}–"
                       f"{f['fin_s'] // 60}:{f['fin_s'] % 60:02d} · {f['titulo']}", f["resumen"]]
    return "\n".join(lineas) + "\n"


def leer_contenido(video_id: str) -> contenido.ContenidoVideo | None:
    ruta = DATOS / "contenido" / f"{video_id}.json"
    return contenido.ContenidoVideo.model_validate_json(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


async def procesar(v: dict, forzar: bool, con_audio: bool, solo_transcribir: bool = False) -> dict | None:
    print(f"▶ {v['id']} · {v['titulo']}")
    trans = await transcribir(v, con_audio)
    if solo_transcribir:
        print(f"   ✔ transcripción ({trans['origen']}, {len(trans['segmentos'])} segmentos)")
        return None
    ruta = DATOS / "recortador" / f"{v['id']}.json"
    if ruta.exists() and not forzar:
        guardado = leer(ruta)
        if not (guardado.get("generado") == "simulado" and config.modo() in IA_REAL):
            return guardado
    global _gastado_eur
    if TOPE_EUR is not None and _gastado_eur >= TOPE_EUR:
        print(f"   ⏸ no se procesa: ya se han gastado {_gastado_eur:.3f} € (tope {TOPE_EUR} €)")
        return leer(ruta) if ruta.exists() else None
    try:
        resultado, metricas = await recortador.recortar(v["id"], v["titulo"], trans)
    except Exception as e:  # noqa: BLE001 — un vídeo fallido no debe parar el resto
        print(f"   ✖ falló: {e}")
        return leer(ruta) if ruta.exists() else None
    if not metricas.get("simulado"):
        _gastado_eur += metricas.get("coste_eur", 0)
    resultado |= {"generado": "simulado" if metricas.get("simulado") else config.modelo("general"),
                  "revisado": False, "metricas": metricas}
    escribir(ruta, resultado)
    (DATOS / "revision").mkdir(exist_ok=True)
    (DATOS / "revision" / f"{v['id']}.md").write_text(informe_revision(v, resultado), encoding="utf-8")
    print(f"   ✔ {len(resultado['fragmentos'])} fragmentos · {metricas.get('tokens_entrada')} → "
          f"{metricas.get('tokens_salida')} tokens · {metricas.get('coste_eur')} € · {metricas.get('latencia_ms')} ms")
    return resultado


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", nargs="*")
    ap.add_argument("--forzar", action="store_true")
    ap.add_argument("--descargar-audio", action="store_true")
    ap.add_argument("--paralelo", type=int, default=4)
    ap.add_argument("--solo-transcribir", action="store_true", help="no ejecuta el Recortador")
    ap.add_argument("--solo-montar", action="store_true",
                    help="no llama a la IA: monta catalogo.json con lo ya generado")
    ap.add_argument("--sin-audio", action="store_true",
                    help="no transcribe audio: usa los subtítulos de YouTube como transcripción provisional")
    ap.add_argument("--whisper-local", action="store_true",
                    help="transcribe en este equipo con faster-whisper (gratis; uv sync --extra transcripcion)")
    ap.add_argument("--tope-eur", type=float, help="deja de lanzar vídeos al Recortador al pasar este gasto")
    args = ap.parse_args()
    global SIN_AUDIO, WHISPER_LOCAL, TOPE_EUR
    SIN_AUDIO, WHISPER_LOCAL, TOPE_EUR = args.sin_audio, args.whisper_local, args.tope_eur

    manifiesto = leer(DATOS / "videos.json")
    print(f"Modo IA: {config.modo()}")
    sem = asyncio.Semaphore(args.paralelo)
    todos = [v for m in manifiesto["modulos"] for v in m["videos"]]
    elegidos = [v for v in todos if not args.solo or v["id"] in args.solo]

    async def uno(v):
        async with sem:
            return v["id"], await procesar(v, args.forzar, args.descargar_audio, args.solo_transcribir)
    resultados = {} if args.solo_montar else dict(await asyncio.gather(*(uno(v) for v in elegidos)))
    if args.solo_transcribir:
        return
    if _gastado_eur:
        print(f"\nGasto del Recortador en esta ejecución: {_gastado_eur:.3f} €")

    # Montar el catálogo con todo lo que haya generado (también de ejecuciones anteriores)
    catalogo = {k: manifiesto[k] for k in ("curso", "recompensas")}
    catalogo["modulos"] = []
    avisos = []
    for m in manifiesto["modulos"]:
        mod = {"id": m["id"], "titulo": m["titulo"], "videos": []}
        for v in m["videos"]:
            r = resultados.get(v["id"])
            ruta = DATOS / "recortador" / f"{v['id']}.json"
            if r is None and ruta.exists():
                r = leer(ruta)
            trans = DATOS / "transcripciones" / f"{v['id']}.json"
            item = {"id": v["id"], "titulo": v["titulo"], "descripcion": v.get("descripcion", ""),
                    "youtube_id": v["youtube_id"],
                    "url_video": f"/videos/{v['id']}.mp4", "duracion_s": v["duracion_s"],
                    "origen_transcripcion": leer(trans)["origen"] if trans.exists() else None}
            if r:
                item |= {k: r[k] for k in ("resumen", "conceptos", "nivel", "fragmentos", "generado", "revisado")}
                item, avisos_video = contenido.unir(item, leer_contenido(v["id"]))
                avisos += avisos_video
            mod["videos"].append(item)
        catalogo["modulos"].append(mod)
    escribir(DATOS / "catalogo.json", catalogo)
    kb = (DATOS / "catalogo.json").stat().st_size / 1024
    print(f"\ncatalogo.json listo ({kb:.0f} KB)")
    for a in avisos:
        print(f"   ⚠ {a}")


if __name__ == "__main__":
    asyncio.run(main())

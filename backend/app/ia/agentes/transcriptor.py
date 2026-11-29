"""Agente Transcriptor (offline, una vez por vídeo). Instrucciones: agentes/transcriptor.md

Dos orígenes, igual que en 480 Academy (solo el ~30 % del catálogo tiene transcripción):
- `desde_vtt`: el vídeo ya tiene subtítulos (los de YouTube en el prototipo). Coste 0.
- `con_whisper_scaleway`: no los tiene; se transcribe el audio con Whisper en Scaleway (París, UE).

Salida común: {"video_id", "origen", "duracion_s", "segmentos": [{"inicio", "fin", "texto"}]}
con segmentos de ~15 s, que es lo que consume el Recortador.
"""

from __future__ import annotations

import re
from pathlib import Path

import httpx

from .. import almacen, config

_TIEMPO = re.compile(r"(\d+):(\d{2}):(\d{2})\.(\d{3})")
_ETIQUETAS = re.compile(r"<[^>]+>")


def _segundos(marca: str) -> float:
    h, m, s, ms = map(int, _TIEMPO.match(marca).groups())
    return h * 3600 + m * 60 + s + ms / 1000


def desde_vtt(ruta: Path) -> list[dict]:
    """Lee un .vtt de YouTube. Los subtítulos automáticos repiten cada línea dos veces
    ("rolling captions"): nos quedamos solo con la línea nueva de cada bloque."""
    bloques = ruta.read_text(encoding="utf-8").split("\n\n")
    cues = []
    for bloque in bloques:
        lineas = bloque.strip().splitlines()
        cabecera = next((linea for linea in lineas if "-->" in linea), None)
        if not cabecera:
            continue
        inicio, fin = (p.strip().split(" ")[0] for p in cabecera.split("-->"))
        texto_lineas = lineas[lineas.index(cabecera) + 1:]
        con_marcas = [linea for linea in texto_lineas if "<c>" in linea or re.search(r"<\d", linea)]
        if con_marcas:
            texto = _ETIQUETAS.sub("", con_marcas[-1])
        elif len(texto_lineas) == 1 and "<" not in bloque and _segundos(fin) - _segundos(inicio) > 0.05:
            texto = texto_lineas[0]  # subtítulos manuales: una línea limpia por bloque
        else:
            continue
        texto = " ".join(texto.split())
        if texto and (not cues or cues[-1]["texto"] != texto):
            cues.append({"inicio": _segundos(inicio), "fin": _segundos(fin), "texto": texto})
    return agrupar(cues)


def agrupar(cues: list[dict], segundos: float = 15.0) -> list[dict]:
    """Une frases cortas en segmentos de ~15 s (menos tokens, mismo contenido)."""
    segmentos: list[dict] = []
    for c in cues:
        if segmentos and c["inicio"] - segmentos[-1]["inicio"] < segundos:
            segmentos[-1]["fin"] = c["fin"]
            segmentos[-1]["texto"] += " " + c["texto"]
        else:
            segmentos.append(dict(c))
    for s in segmentos:
        s["inicio"], s["fin"] = round(s["inicio"], 1), round(s["fin"], 1)
    return segmentos


def con_whisper_scaleway(ruta_audio: Path, video_id: str) -> list[dict]:
    """Transcribe un audio (mp3, m4a, wav...) con Whisper en Scaleway, con marcas de tiempo
    por segmento (`verbose_json`)."""
    if config.modo() == "simulado" or not config.clave_scaleway():
        raise RuntimeError("La transcripción en Scaleway necesita SCW_SECRET_KEY en .env (o usa --whisper-local)")
    modelo = config.modelo("transcripcion")
    with ruta_audio.open("rb") as f, httpx.Client(timeout=600) as http:
        r = http.post(
            f"{config.URL_SCALEWAY}/audio/transcriptions",
            headers={"Authorization": f"Bearer {config.clave_scaleway()}"},
            data={"model": modelo, "language": "es", "response_format": "verbose_json"},
            files={"file": (ruta_audio.name, f)},
        )
    r.raise_for_status()
    datos = r.json()
    cues = [{"inicio": s["start"], "fin": s["end"], "texto": s["text"].strip()}
            for s in datos.get("segments", [])]
    minutos = (cues[-1]["fin"] / 60) if cues else 0
    almacen.registrar_llamada("transcriptor", modelo, coste_eur=minutos * config.PRECIO_TRANSCRIPCION_MIN_EUR)
    return agrupar(cues)


def con_whisper(ruta_audio: Path) -> list[dict]:
    """Transcribe en local con Whisper (faster-whisper, CPU int8). Gratis y sin enviar
    nada fuera. Requiere: uv sync --extra transcripcion"""
    from faster_whisper import WhisperModel  # import tardío: dependencia opcional y pesada

    nombre = config.WHISPER_LOCAL
    modelo = WhisperModel(nombre, device="cpu", compute_type="int8")
    segmentos, _info = modelo.transcribe(str(ruta_audio), language="es", vad_filter=True,
                                         condition_on_previous_text=False)
    cues = [{"inicio": s.start, "fin": s.end, "texto": s.text.strip()} for s in segmentos]
    almacen.registrar_llamada("transcriptor", f"whisper:{nombre}")  # en local: coste 0
    return agrupar(cues)


def transcribir_audio(ruta_audio: Path, video_id: str, local: bool = False) -> tuple[str, list[dict]]:
    """Whisper en Scaleway (0,003 €/min) o, con `local`, Whisper en este equipo (gratis)."""
    if local:
        return "whisper", con_whisper(ruta_audio)
    return "whisper_scaleway", con_whisper_scaleway(ruta_audio, video_id)


def documento(video_id: str, origen: str, segmentos: list[dict]) -> dict:
    return {
        "video_id": video_id,
        "origen": origen,
        "duracion_s": round(segmentos[-1]["fin"]) if segmentos else 0,
        "segmentos": segmentos,
    }

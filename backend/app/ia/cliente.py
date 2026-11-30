"""Única puerta de salida hacia la IA (Scaleway Generative APIs, París).

Reglas que se cumplen aquí y en ningún otro sitio:
- La API key solo vive en el backend.
- Toda llamada queda registrada (almacen.ia_llamada) con tokens, coste en €, latencia,
  versión del prompt y resultado; nunca con el texto.
- Plazo TOTAL por agente (plazo_s en su ficha), reintentos incluidos: los agentes que
  responden al alumno dan su plan B antes de 10 s pase lo que pase (HU2, HU5, HU9).
- Si una salida JSON no es válida, se reintenta UNA vez indicándole al modelo el error
  (solo si queda tiempo).
- Cortacircuitos: tras 5 fallos seguidos del proveedor, durante 60 s ni se intenta; todos
  los agentes pasan directamente a su plan B en vez de hacer esperar a cada alumno.
- En modo "simulado" no sale nada a la red: cada agente aporta su simulador.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Callable, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from . import almacen, config
from .prompts import FichaAgente

M = TypeVar("M", bound=BaseModel)
Simulador = Callable[[list[dict]], str]

MARGEN_REINTENTO_S = 3.0      # si queda menos, no se reintenta: mejor el plan B ya
FALLOS_PARA_CORTAR = 5
SEGUNDOS_CORTADO = 60.0


class ErrorIA(Exception):
    """La IA no ha podido responder (red, cuota del proveedor, plazo, salida inválida...)."""


@dataclass
class RespuestaIA:
    texto: str
    modelo: str
    tokens_entrada: int
    tokens_salida: int
    latencia_ms: int
    coste_eur: float
    simulado: bool
    tokens_cache: int = 0

    def metricas(self) -> dict:
        return {
            "modelo": self.modelo,
            "tokens_entrada": self.tokens_entrada,
            "tokens_salida": self.tokens_salida,
            "latencia_ms": self.latencia_ms,
            "coste_eur": round(self.coste_eur, 6),
            "simulado": self.simulado,
        }


def coste(modelo: str, tokens_entrada: int, tokens_salida: int, tokens_cache: int = 0) -> float:
    """Coste en € con los precios de Scaleway (config.PRECIOS_TOKENS_EUR)."""
    precio_in, precio_out, precio_cache = config.PRECIOS_TOKENS_EUR.get(modelo, (0.60, 1.80, 0.12))
    return ((tokens_entrada - tokens_cache) * precio_in + tokens_cache * precio_cache
            + tokens_salida * precio_out) / 1_000_000


# Margen extra de tokens de salida cuando el modelo razona: el razonamiento cuenta dentro de
# max_tokens, y sin margen se comería la respuesta (JSON cortado).
_MARGEN_RAZONAMIENTO = {"none": 0, "low": 2000, "high": 8000, "xhigh": 12000, "max": 16000}


def _estimar_tokens(texto: str) -> int:
    return max(1, len(texto) // 4)


# ---------- Conexión compartida y cortacircuitos ----------

_http: httpx.AsyncClient | None = None
_fallos_seguidos = 0
_cortado_hasta = 0.0


def _cliente_http() -> httpx.AsyncClient:
    """Un único cliente para todo el proceso: reutiliza la conexión TLS entre llamadas."""
    global _http
    if _http is None or _http.is_closed:
        _http = httpx.AsyncClient(base_url=config.URL_SCALEWAY)
    return _http


def reiniciar_cortacircuitos() -> None:
    global _fallos_seguidos, _cortado_hasta
    _fallos_seguidos, _cortado_hasta = 0, 0.0


def _anotar(ok: bool) -> None:
    global _fallos_seguidos, _cortado_hasta
    if ok:
        _fallos_seguidos = 0
        return
    _fallos_seguidos += 1
    if _fallos_seguidos >= FALLOS_PARA_CORTAR:
        _cortado_hasta = time.monotonic() + SEGUNDOS_CORTADO


def _registrar(ficha: FichaAgente, request_id: str, resultado: str, resp: RespuestaIA | None = None,
               latencia_ms: int = 0) -> None:
    almacen.registrar_llamada(
        ficha.nombre, resp.modelo if resp else ficha.modelo, version=ficha.version, request_id=request_id,
        tokens_entrada=resp.tokens_entrada if resp else 0, tokens_salida=resp.tokens_salida if resp else 0,
        tokens_cache=resp.tokens_cache if resp else 0, coste_eur=resp.coste_eur if resp else 0.0,
        latencia_ms=resp.latencia_ms if resp else latencia_ms,
        simulado=resp.simulado if resp else config.modo() == "simulado", resultado=resultado)


async def completar(
    ficha: FichaAgente,
    mensajes: list[dict],
    *,
    json_mode: bool = False,
    esquema_json: dict | None = None,
    simulador: Simulador | None = None,
    max_tokens: int | None = None,
    limite: float | None = None,
    request_id: str = "",
    registrar: bool = True,
) -> RespuestaIA:
    """Envía [system + mensajes] al modelo de la ficha y devuelve el texto de la respuesta.

    `esquema_json`: el modelo queda OBLIGADO a generar JSON que cumple ese esquema
    (salida estructurada de Scaleway). `limite`: instante (time.monotonic) a partir del cual
    ya no se espera; por defecto, ahora + ficha.plazo_s."""
    todos = [{"role": "system", "content": ficha.prompt_sistema}, *mensajes]
    modelo = ficha.modelo
    inicio = time.perf_counter()
    limite = limite or time.monotonic() + ficha.plazo_s
    request_id = request_id or uuid.uuid4().hex[:12]

    if config.modo() == "simulado":
        if simulador is None:
            raise ErrorIA(f"El agente {ficha.nombre} no tiene simulador")
        await asyncio.sleep(0.05)  # que la interfaz vea un "cargando" realista
        texto = simulador(todos)
        t_in = sum(_estimar_tokens(m["content"]) for m in todos)
        t_out = _estimar_tokens(texto)
        resp = RespuestaIA(texto, modelo, t_in, t_out, int((time.perf_counter() - inicio) * 1000),
                           coste(modelo, t_in, t_out), simulado=True)
        if registrar:
            _registrar(ficha, request_id, "ok", resp)
        return resp

    cuerpo = {
        "model": modelo,
        "messages": todos,
        "temperature": ficha.temperatura,
        "max_tokens": (max_tokens or ficha.max_tokens) + _MARGEN_RAZONAMIENTO.get(ficha.razonamiento, 0),
        "reasoning_effort": ficha.razonamiento,
    }
    if esquema_json:
        # Salida estructurada: el modelo queda obligado a cumplir el esquema del agente.
        cuerpo["response_format"] = {"type": "json_schema",
                                     "json_schema": {"name": ficha.nombre, "schema": esquema_json}}
    elif json_mode:
        cuerpo["response_format"] = {"type": "json_object"}
    try:
        datos = await _post_con_reintentos("/chat/completions", cuerpo, limite)
    except ErrorIA as e:
        _registrar(ficha, request_id, getattr(e, "resultado", "http_error"),
                   latencia_ms=int((time.perf_counter() - inicio) * 1000))
        raise
    uso = datos.get("usage", {})
    t_in, t_out = uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0)
    t_cache = (uso.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    texto = datos["choices"][0]["message"].get("content") or ""
    resp = RespuestaIA(texto=texto, modelo=modelo, tokens_entrada=t_in, tokens_salida=t_out,
                       latencia_ms=int((time.perf_counter() - inicio) * 1000),
                       coste_eur=coste(modelo, t_in, t_out, t_cache), simulado=False, tokens_cache=t_cache)
    if registrar:
        _registrar(ficha, request_id, "ok", resp)
    return resp


def _error(mensaje: str, resultado: str) -> ErrorIA:
    e = ErrorIA(mensaje)
    e.resultado = resultado
    return e


async def _post_con_reintentos(ruta: str, cuerpo: dict, limite: float) -> dict:
    if not config.clave_scaleway():
        raise _error("Falta SCW_SECRET_KEY en .env (o usa IA_MODO=simulado)", "http_error")
    if time.monotonic() < _cortado_hasta:
        raise _error("Scaleway ha fallado varias veces seguidas: plan B durante un minuto", "circuito_abierto")
    cabeceras = {"Authorization": f"Bearer {config.clave_scaleway()}"}
    ultimo_error, resultado = "desconocido", "http_error"
    for intento in range(3):
        quedan = limite - time.monotonic()
        if quedan <= 0.5 or (intento and quedan < MARGEN_REINTENTO_S):
            ultimo_error, resultado = ultimo_error if intento else "sin tiempo", "timeout"
            break
        try:
            r = await _cliente_http().post(ruta, json=cuerpo, headers=cabeceras, timeout=quedan)
            if r.status_code == 200:
                _anotar(True)
                return r.json()
            ultimo_error, resultado = f"HTTP {r.status_code}: {r.text[:200]}", "http_error"
            if r.status_code == 400 and cuerpo.get("response_format", {}).get("type") == "json_schema":
                # Esquema no admitido por el modelo: JSON libre y se valida después
                cuerpo = {**cuerpo, "response_format": {"type": "json_object"}}
                continue
            if r.status_code not in (429, 500, 502, 503, 504):
                break  # error nuestro (400, 401...): no tiene sentido reintentar
        except httpx.TimeoutException as e:
            ultimo_error, resultado = repr(e), "timeout"
        except httpx.HTTPError as e:
            ultimo_error, resultado = repr(e), "http_error"
        await asyncio.sleep(min(0.8 * 2**intento, max(0.0, limite - time.monotonic() - MARGEN_REINTENTO_S)))
    # Solo cuenta para cortar un fallo de verdad (red caída, 5xx…). Un timeout es lentitud: si
    # contara, con Scaleway lento se cortaban TODAS las IAs un minuto (30/11).
    if resultado != "timeout":
        _anotar(False)
    raise _error(f"Scaleway no ha respondido: {ultimo_error}", resultado)


# ---------- Salidas estructuradas ----------

def extraer_json(texto: str):
    """Acepta JSON puro o envuelto en ```json ... ```. Primero se intenta tal cual: una
    respuesta JSON válida puede llevar bloques ``` de código DENTRO de sus textos."""
    texto = texto.strip()
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass
    bloque = re.match(r"```(?:json)?\s*(.*)```\s*$", texto, re.S)
    if bloque:
        texto = bloque.group(1).strip()
    if not texto.startswith(("{", "[")):
        inicio = texto.find("{")
        fin = texto.rfind("}")
        if inicio != -1 and fin > inicio:
            texto = texto[inicio:fin + 1]
    return json.loads(texto)


async def completar_json(
    ficha: FichaAgente,
    mensajes: list[dict],
    esquema: type[M],
    *,
    simulador: Simulador | None = None,
    validar: Callable[[M], list[str]] | None = None,
    max_tokens: int | None = None,
) -> tuple[M, list[RespuestaIA]]:
    """Pide JSON, lo valida con Pydantic (y con `validar`, que devuelve errores de negocio).

    Si falla y queda tiempo, reintenta una vez añadiendo el error a la conversación para que
    el modelo lo corrija. Todo dentro del plazo de la ficha. Devuelve el objeto validado y las
    respuestas usadas (para métricas)."""
    respuestas: list[RespuestaIA] = []
    conversacion = list(mensajes)
    ultimo_texto = ""
    errores: list[str] = []
    request_id = uuid.uuid4().hex[:12]
    limite = time.monotonic() + ficha.plazo_s
    inicio = time.perf_counter()
    try:
        async with asyncio.timeout(ficha.plazo_s):
            for intento in range(2):
                if intento and limite - time.monotonic() < MARGEN_REINTENTO_S:
                    break
                resp = await completar(ficha, conversacion, json_mode=True, simulador=simulador,
                                       esquema_json=_sin_longitudes(esquema.model_json_schema()),
                                       max_tokens=max_tokens, limite=limite, request_id=request_id,
                                       registrar=False)
                respuestas.append(resp)
                try:
                    objeto = esquema.model_validate(extraer_json(resp.texto))
                    errores = textos_cortados(objeto.model_dump()) + (validar(objeto) if validar else [])
                except (json.JSONDecodeError, ValidationError) as e:
                    errores = [str(e)[:800]]
                    ultimo_texto = resp.texto
                _registrar(ficha, request_id, "salida_invalida" if errores else "ok", resp)
                if not errores:
                    return objeto, respuestas
                conversacion = [
                    *mensajes,
                    {"role": "assistant", "content": resp.texto},
                    {"role": "user", "content": "Tu respuesta no es válida:\n- " + "\n- ".join(errores)
                     + "\nDevuelve de nuevo el JSON completo y corregido, sin texto adicional."},
                ]
    except TimeoutError as e:
        _registrar(ficha, request_id, "timeout", latencia_ms=int((time.perf_counter() - inicio) * 1000))
        raise _error(f"{ficha.nombre}: sin respuesta en {ficha.plazo_s:.0f} s", "timeout") from e
    muestra = ultimo_texto.strip()[:160].replace("\n", " ") if ultimo_texto else ""
    raise _error(f"{ficha.nombre}: salida inválida tras reintentar: {errores}"
                 + (f" · la respuesta empezaba por: {muestra!r}" if muestra else ""), "salida_invalida")


def _sin_longitudes(esquema):
    """Quita maxLength del esquema que se envía al modelo. Con salida estructurada, el límite
    se aplica al generar y CORTA el texto a mitad de palabra; mejor que el modelo escriba la
    frase entera y que Pydantic lo compruebe después (si se pasa, se reintenta)."""
    if isinstance(esquema, dict):
        return {k: _sin_longitudes(v) for k, v in esquema.items() if k != "maxLength"}
    if isinstance(esquema, list):
        return [_sin_longitudes(v) for v in esquema]
    return esquema


def _textos(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _textos(v)
    elif isinstance(x, list):
        for v in x:
            yield from _textos(v)


def textos_cortados(datos) -> list[str]:
    """Comprobación común a TODOS los agentes: un texto con una ` sin cerrar casi siempre está
    cortado (el modelo escribió código con comillas dobles y eso cerró la cadena JSON)."""
    cortados = [t for t in _textos(datos)
                if t.count("`") % 2
                # Un texto largo que termina en letra, coma o paréntesis abierto se ha cortado
                # (p. ej. en unas comillas dobles: «can only concatenate str (not»)
                or (len(t) > 150 and re.search(r"[\w,(]\s*$", t) and not t.rstrip().endswith("..."))]
    if not cortados:
        return []
    return ["estos textos están cortados o tienen una ` sin cerrar; escribe el código Python con comillas "
            f"simples ('así'), nunca dobles: {[t[:60] for t in cortados[:3]]}"]


def metricas(respuestas: list[RespuestaIA]) -> dict:
    """Suma varias respuestas (p. ej. un reintento) en un único bloque de métricas."""
    if not respuestas:
        return {"llamadas": 0, "coste_eur": 0.0}
    return {
        "modelo": respuestas[-1].modelo,
        "llamadas": len(respuestas),
        "tokens_entrada": sum(r.tokens_entrada for r in respuestas),
        "tokens_salida": sum(r.tokens_salida for r in respuestas),
        "latencia_ms": sum(r.latencia_ms for r in respuestas),
        "coste_eur": round(sum(r.coste_eur for r in respuestas), 6),
        "simulado": respuestas[-1].simulado,
    }

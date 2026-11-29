"""Carga las instrucciones de cada agente desde agentes/<nombre>.md.

Los ficheros Markdown son a la vez documentación (entregable del reto) y la fuente
real de los prompts: lo que lee el jurado es exactamente lo que recibe el modelo.

Formato de cada fichero:

    ---
    modelo: general          # pequeno | general | transcripcion
    temperatura: 0.3
    max_tokens: 400
    razonamiento: none       # none | low | high | xhigh | max (opcional; por defecto none)
    plazo_s: 8               # tiempo máximo TOTAL de la respuesta, reintentos incluidos
    ---
    # Título y documentación libre...

    ## Prompt del sistema

    ```text
    ...instrucciones que se envían como mensaje "system"...
    ```
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache

from . import config


@dataclass(frozen=True)
class FichaAgente:
    nombre: str
    tipo_modelo: str
    temperatura: float
    max_tokens: int
    prompt_sistema: str
    razonamiento: str = "none"   # none | low | high | xhigh | max (reasoning_effort de DeepSeek)
    plazo_s: float = 300.0       # tiempo máximo total (los agentes que responden al alumno: < 10 s)

    @property
    def version(self) -> str:
        """Huella de todo lo que cambia la salida (prompt, modelo y parámetros). Va en las claves
        de caché y en el registro: si cambias el prompt, no se sirve una respuesta vieja y se
        puede comparar el coste y los errores de cada versión."""
        huella = f"{self.prompt_sistema}|{self.modelo}|{self.temperatura}|{self.razonamiento}|{self.max_tokens}"
        return hashlib.sha1(huella.encode()).hexdigest()[:8]

    @property
    def modelo(self) -> str:
        """MODELO_<AGENTE> (p. ej. MODELO_RECORTADOR) permite fijar un modelo para un agente concreto;
        si no, el del tipo (pequeno/general) del proveedor elegido."""
        import os
        return os.getenv(f"MODELO_{self.nombre.upper()}", "").strip() or config.modelo(self.tipo_modelo)


_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
_PROMPT = re.compile(r"^## Prompt del sistema\s*\n+```text\n(.*?)\n```", re.S | re.M)


@lru_cache
def cargar(nombre: str) -> FichaAgente:
    ruta = config.DIR_AGENTES / f"{nombre}.md"
    texto = ruta.read_text(encoding="utf-8")

    cabecera = _FRONTMATTER.match(texto)
    if not cabecera:
        raise ValueError(f"{ruta} no tiene cabecera '---'")
    meta = {}
    for linea in cabecera.group(1).splitlines():
        linea = linea.split("#", 1)[0].strip()
        if ":" in linea:
            clave, valor = linea.split(":", 1)
            meta[clave.strip()] = valor.strip()

    prompt = _PROMPT.search(texto)
    if not prompt:
        raise ValueError(f"{ruta} no tiene la sección '## Prompt del sistema' con un bloque ```text")

    return FichaAgente(
        nombre=nombre,
        tipo_modelo=meta.get("modelo", "general"),
        temperatura=float(meta.get("temperatura", 0.3)),
        max_tokens=int(meta.get("max_tokens", 500)),
        prompt_sistema=prompt.group(1).strip(),
        razonamiento=meta.get("razonamiento", "none"),
        plazo_s=float(meta.get("plazo_s", 300)),
    )

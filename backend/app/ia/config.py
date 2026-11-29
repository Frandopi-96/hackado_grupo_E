"""Configuración de la capa de IA.

Todo se lee de variables de entorno (en Docker, del .env de la raíz vía docker-compose.yml;
en local, también de backend/.env) en el momento de usarlo, para que los tests y el
despliegue puedan cambiarlo sin tocar código.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ_BACKEND = Path(__file__).resolve().parents[2]
RAIZ_REPO = RAIZ_BACKEND.parent

load_dotenv(RAIZ_BACKEND / ".env")
load_dotenv(RAIZ_REPO / ".env")

# Instrucciones de los agentes (fuente única de verdad de los prompts) y datos del curso.
# En Docker se montan como volúmenes de solo lectura (ver docker-compose.yml).
DIR_AGENTES = Path(os.getenv("IA_DIR_AGENTES", RAIZ_REPO / "agentes"))
DIR_DATOS = Path(os.getenv("IA_DIR_DATOS", RAIZ_REPO / "datos"))

# Scaleway Generative APIs (servidores en París, UE). API compatible con OpenAI.
URL_SCALEWAY = "https://api.scaleway.ai/v1"

# Precios de Scaleway (región París, consultados el 27/11/2026) en €/millón de tokens:
# (entrada, salida, entrada en caché). Todo el coste se mide y se guarda en euros.
PRECIOS_TOKENS_EUR: dict[str, tuple[float, float, float]] = {
    "deepseek-v4-flash-0731": (0.40, 0.80, 0.08),
    "deepseek-v4.1-flash-1017": (0.60, 1.80, 0.12),
}
PRECIO_TRANSCRIPCION_MIN_EUR = 0.003  # €/minuto de audio (whisper-large-v3 en Scaleway)

# Un único modelo de texto para todos los agentes: DeepSeek V4 Flash. Misma nota que V4.1 en
# evals/ (26/26) por un tercio menos; ver docs/decisiones.md. Se puede cambiar por agente con
# MODELO_<AGENTE> (p. ej. MODELO_PROFESOR) sin tocar código.
_MODELOS = {"pequeno": "deepseek-v4-flash-0731", "general": "deepseek-v4-flash-0731",
            "transcripcion": "whisper-large-v3"}
WHISPER_LOCAL = "large-v3-turbo"  # faster-whisper en local (scripts/procesar_catalogo.py --whisper-local)


def clave_scaleway() -> str:
    return os.getenv("SCW_SECRET_KEY", "").strip()


def modo() -> str:
    """Proveedor de IA, se elige con IA_MODO:
    - 'scaleway': Scaleway Generative APIs (París, UE). El proveedor real.
    - 'simulado': respuestas de prueba sin red ni coste (tests y frontend).
    Si no se indica: 'scaleway' si hay SCW_SECRET_KEY, 'simulado' si no."""
    elegido = os.getenv("IA_MODO", "").strip().lower()
    if elegido in {"scaleway", "simulado"}:
        return elegido
    return "scaleway" if clave_scaleway() else "simulado"


def modelo(tipo: str) -> str:
    """tipo: 'pequeno' (Selector), 'general' (resto de agentes) o 'transcripcion'."""
    return os.getenv(f"MODELO_{tipo.upper()}", "").strip() or _MODELOS[tipo]


def cupo(agente: str) -> int | None:
    """Consultas al mes por alumno. None = sin cupo (agentes que no lanza el alumno)."""
    por_defecto = {"profesor": 100, "examinador": 50}
    if agente not in por_defecto:
        return None
    return int(os.getenv(f"CUPO_{agente.upper()}", "").strip() or por_defecto[agente])


def token_tutor() -> str:
    """Clave que protege los endpoints de tutor (Analizador) hasta que exista el rol de tutor."""
    return os.getenv("IA_TOKEN_TUTOR", "").strip()


def motor_bd() -> str:
    """Dónde guarda la IA su memoria (ver almacen.py):
    - 'postgres': la PostgreSQL de la aplicación, en tablas propias ia_* (Docker y producción).
    - 'sqlite': un fichero temporal, solo para los tests y los scripts locales sin Docker.
    PostgreSQL siempre que haya POSTGRES_USER, salvo que IA_BD pida un fichero a propósito."""
    if os.getenv("IA_BD", "").strip():
        return "sqlite"
    return "postgres" if os.getenv("POSTGRES_USER", "").strip() else "sqlite"


def ruta_bd() -> Path:
    """Fichero SQLite de los tests y los scripts locales (IA_BD)."""
    return Path(os.getenv("IA_BD", "").strip() or RAIZ_BACKEND / "datos_ia.sqlite")


# Retención (RGPD, minimización): las dudas, intentos y eventos se borran a los 90 días;
# el registro de llamadas (sin texto ni alumno) se guarda un año para medir costes.
DIAS_RETENCION = int(os.getenv("IA_DIAS_RETENCION", "90"))
DIAS_RETENCION_LLAMADAS = 365
# Una evaluación (test previo o mini reto) abierta caduca sola si el alumno no la cierra.
MINUTOS_EVALUACION = 45


def ruta_catalogo() -> Path:
    return Path(os.getenv("CATALOGO", DIR_DATOS / "catalogo.json"))

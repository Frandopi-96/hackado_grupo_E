"""Preparación común de los tests de IA: modo simulado (sin red ni coste), catálogo de
prueba y la API sin PostgreSQL (la sesión y el perfil se sustituyen por dobles).

La memoria de la IA va en un SQLite temporal por test. Con IA_TEST_POSTGRES=1 va en la
PostgreSQL configurada y VACÍA las tablas ia_* antes de cada test: solo en una base de pruebas.

    cd backend && uv run pytest                          # en local, solo los tests de IA
    docker compose exec backend python -m pytest tests   # en Docker, todos
    docker compose exec -e IA_TEST_POSTGRES=1 backend python -m pytest tests/ia   # memoria en PostgreSQL
"""

import json
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app.ia import almacen, catalogo, cliente, router

ALUMNO = {"id": uuid.UUID("00000000-0000-4000-8000-000000000001"), "nombre": "Prueba", "es_menor": False}
PERFIL = {"nivel": "otro_lenguaje", "intereses": ["web"], "objetivo": "empleo",
          "disponibilidad_min": 15, "por_empresa": False}

_VARIABLES = ("MODELO_PEQUENO", "MODELO_GENERAL", "MODELO_TRANSCRIPCION", "MODELO_RECORTADOR", "MODELO_PROFESOR",
              "MODELO_EXAMINADOR", "MODELO_SELECTOR", "MODELO_ANALIZADOR", "CUPO_PROFESOR", "CUPO_EXAMINADOR",
              "IA_TOKEN_TUTOR", "SCW_SECRET_KEY")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("IA_MODO", "simulado")
    if os.getenv("IA_TEST_POSTGRES"):
        monkeypatch.delenv("IA_BD", raising=False)
        for tabla in (*almacen.TABLAS_DEL_ALUMNO, "ia_cache", "ia_llamada"):
            almacen._sql(f"DELETE FROM {tabla}")
    else:
        monkeypatch.setenv("IA_BD", str(tmp_path / "ia.sqlite"))
    for var in _VARIABLES:
        monkeypatch.delenv(var, raising=False)  # que el .env local no influya (ni gaste: sin clave real)
    cat = {
        "curso": {"id": "python-intro", "titulo": "Introducción a Python"},
        "recompensas": [],
        "modulos": [
            {"id": 1, "titulo": "Primeros pasos", "videos": [
                {"id": "v01", "titulo": "Introducción", "duracion_s": 600, "nivel": "basico",
                 "conceptos": ["historia"], "resumen": "Historia de Python.",
                 "fragmentos": [{"id": "v01-f1", "titulo": "Historia", "inicio_s": 0, "fin_s": 300, "resumen": "Quién creó Python."},
                                {"id": "v01-f2", "titulo": "Características", "inicio_s": 300, "fin_s": 600, "resumen": "Interpretado."}],
                 "mini_reto": {"enunciado": "Explica qué es un lenguaje interpretado.",
                               "criterios": ["Dice que se ejecuta línea a línea", "Lo compara con compilado", "Pone un ejemplo"],
                               "solucion_referencia": "..."}}]},
            {"id": 2, "titulo": "Control de flujo", "videos": [
                {"id": "v02", "titulo": "Condicionales", "duracion_s": 1200, "nivel": "basico", "conceptos": ["if"]},
                {"id": "v03", "titulo": "Bucles", "duracion_s": 900, "nivel": "intermedio", "conceptos": ["for"]}]},
        ],
    }
    ruta = tmp_path / "catalogo.json"
    ruta.write_text(json.dumps(cat), encoding="utf-8")
    monkeypatch.setenv("CATALOGO", str(ruta))
    catalogo.recargar()
    cliente.reiniciar_cortacircuitos()
    router._informes.clear()
    router._lecturas.clear()
    yield
    catalogo.recargar()


@pytest.fixture
def capturar_mensajes(monkeypatch):
    """Lista con TODO lo que se enviaría a la IA (un elemento por llamada)."""
    enviado: list[str] = []
    original = cliente.completar

    async def espia(ficha, mensajes, **kw):
        enviado.append(json.dumps(mensajes, ensure_ascii=False))
        return await original(ficha, mensajes, **kw)
    monkeypatch.setattr(cliente, "completar", espia)
    return enviado


@pytest.fixture
def api():
    """Cliente HTTP sin sesión ni base de datos (sin `with`: no arranca PostgreSQL)."""
    from app.db import get_conn
    from app.main import app

    class SinBaseDeDatos:
        def execute(self, *_a, **_k):
            raise AssertionError("este test no debería consultar PostgreSQL")
    app.dependency_overrides[get_conn] = lambda: SinBaseDeDatos()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def api_con_sesion(api):
    """Como `api`, con un alumno con sesión iniciada y el formulario ya contestado."""
    from app.auth import alumno_actual
    from app.main import app
    from app.perfil import leer_perfil
    app.dependency_overrides[alumno_actual] = lambda: ALUMNO
    app.dependency_overrides[leer_perfil] = lambda: dict(PERFIL)
    return api

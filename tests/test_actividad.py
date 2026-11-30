"""Racha y puntos del alumno (bucle diario). Se ejecutan en Docker, contra PostgreSQL."""

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.actividad import PUNTOS, racha
from app.db import conectar
from app.main import app


@pytest.fixture(scope="module", autouse=True)
def limpiar():
    yield
    with conectar() as conn:
        conn.execute("DELETE FROM alumno WHERE email LIKE 'test-act-%%@ejemplo.com'")


@pytest.fixture
def client():
    with TestClient(app) as c:
        r = c.post("/api/auth/registro", json={"nombre": "Ana", "apellidos": "Prueba", "email": f"test-act-{uuid.uuid4().hex[:10]}@ejemplo.com",
                                               "password": "contrasena-segura-1", "es_menor": False})
        assert r.status_code == 201
        yield c


def test_la_racha_cuenta_dias_seguidos_y_no_se_pierde_hasta_que_acaba_el_dia():
    hoy = date(2026, 11, 30)
    d = lambda n: hoy - timedelta(days=n)
    assert racha({d(0), d(1), d(2)}, hoy) == 3
    assert racha({d(1), d(2)}, hoy) == 2          # hoy aún no ha estudiado: sigue viva
    assert racha({d(0), d(2)}, hoy) == 1          # ayer no: se cortó
    assert racha(set(), hoy) == 0


def test_alumno_nuevo_sin_actividad(client):
    datos = client.get("/api/actividad").json()
    assert datos["racha"] == 0 and datos["xp"] == 0 and datos["hoy"] is False
    assert len(datos["semana"]) == 7


def test_estudiar_hoy_suma_racha_y_puntos(client):
    client.post("/api/ia/eventos", json={"eventos": [
        {"tipo": "respuesta_fragmento", "video_id": "v01", "fragmento_id": "v01-f1", "valor": 1},
        {"tipo": "respuesta_fragmento", "video_id": "v01", "fragmento_id": "v01-f2", "valor": 0},
        {"tipo": "tarjeta", "video_id": "v01", "valor": 1}]})
    client.post("/api/videos/v01/visto")
    datos = client.get("/api/actividad").json()
    assert datos["racha"] == 1 and datos["hoy"] is True and datos["semana"][-1]["activo"] is True
    assert datos["xp"] == PUNTOS["video"] + PUNTOS["acierto"] + PUNTOS["tarjeta"]


def test_sin_sesion():
    with TestClient(app) as c:
        assert c.get("/api/actividad").status_code == 401


def test_yo_devuelve_el_alumno_de_la_sesion(client):
    datos = client.get("/api/auth/yo").json()
    assert datos["nombre"] == "Ana" and set(datos) == {"id", "nombre", "es_menor"}
    with TestClient(app) as otro:
        assert otro.get("/api/auth/yo").status_code == 401


def test_el_tutor_ve_los_nombres_y_las_estadisticas_de_un_alumno(client, monkeypatch):
    monkeypatch.setenv("IA_TOKEN_TUTOR", "clave-tutor-prueba")
    tutor = {"X-Token-Tutor": "clave-tutor-prueba"}
    client.post("/api/perfil", json={"nivel": "algo", "intereses": ["datos"], "objetivo": "empleo",
                                     "disponibilidad_min": 30, "por_empresa": False})
    yo = client.get("/api/auth/yo").json()["id"]
    client.post("/api/ia/eventos", json={"eventos": [
        {"tipo": "fragmento_visto", "video_id": "v01", "fragmento_id": "v01-f1", "valor": 0.5},
        {"tipo": "respuesta_fragmento", "video_id": "v01", "fragmento_id": "v01-f1", "valor": 1}]})
    assert client.get("/api/tutor/alumnos").status_code in (401, 403)          # sin clave, cerrado
    lista = client.get("/api/tutor/alumnos", headers=tutor).json()["alumnos"]
    assert {"id": yo, "nombre": "Ana Prueba"} in lista
    datos = client.get(f"/api/ia/tutor/analitica?alumno_id={yo}", headers=tutor).json()
    assert datos["kpis"]["aciertos_pct"] == 100 and datos["kpis"]["visto_medio_pct"] == 50
    assert datos["ficha"]["aciertos"] == 1 and datos["ficha"]["alerta"] in ("rojo", "ambar", "verde")

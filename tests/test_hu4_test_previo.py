"""Tests de la HU4: resumen del vídeo y test previo para saltarlo.

Se ejecutan dentro del contenedor del backend, contra la base de datos de Docker:
    docker compose exec backend python -m pytest tests -q -p no:cacheprovider
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.db import conectar
from app.ia import almacen, catalogo
from app.main import app
from app.videos import ACIERTOS_PARA_APROBAR

VIDEO = "v01"


def _email() -> str:
    return f"test-{uuid.uuid4().hex[:12]}@ejemplo.com"


@pytest.fixture(scope="module", autouse=True)
def limpiar_cuentas_de_prueba():
    yield
    with conectar() as conn:
        conn.execute("DELETE FROM alumno WHERE email LIKE 'test-%%@ejemplo.com'")


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def alumno(client) -> str:
    r = client.post("/api/auth/registro", json={
        "nombre": "Ana", "apellidos": "Prueba", "email": _email(),
        "password": "contrasena-segura-1", "es_menor": False})
    assert r.status_code == 201
    return r.json()["id"]


def _correctas() -> list[int]:
    return [p["correcta"] for p in catalogo.video(VIDEO)["test_previo"]]


def _incorrectas() -> list[int]:
    return [(c + 1) % 4 for c in _correctas()]


def _responder(client, respuestas):
    return client.post(f"/api/videos/{VIDEO}/test", json={"respuestas": respuestas})


def test_ver_video_muestra_resumen_y_no_completado(client, alumno):
    datos = client.get(f"/api/videos/{VIDEO}").json()
    assert datos["resumen"] and datos["tiene_test"]
    assert datos["completado"] is False


def test_el_test_no_envia_las_soluciones(client, alumno):
    datos = client.get(f"/api/videos/{VIDEO}/test").json()
    assert datos["preguntas"]
    for p in datos["preguntas"]:
        assert set(p) == {"enunciado", "opciones"}


def test_aprobar_completa_el_video(client, alumno):
    client.get(f"/api/videos/{VIDEO}/test")
    r = _responder(client, _correctas()).json()
    assert r["aprobado"] is True
    assert r["aciertos"] == r["total"]
    assert len(r["explicaciones"]) == r["total"]
    datos = client.get(f"/api/videos/{VIDEO}").json()
    assert datos["completado"] is True and datos["completado_via"] == "test"


def test_suspender_no_completa_ni_da_las_soluciones(client, alumno):
    r = _responder(client, _incorrectas()).json()
    assert r["aprobado"] is False
    assert "explicaciones" not in r and "correctas" not in r
    assert r["acertadas"] == [False] * r["total"]
    assert client.get(f"/api/videos/{VIDEO}").json()["completado"] is False


def test_umbral_de_aprobado(client, alumno):
    # Acierta una menos de las necesarias: no aprueba
    respuestas = _correctas()
    for i in range(len(respuestas) - ACIERTOS_PARA_APROBAR + 1):
        respuestas[i] = (respuestas[i] + 1) % 4
    assert _responder(client, respuestas).json()["aprobado"] is False


def test_se_puede_volver_a_intentar(client, alumno):
    assert _responder(client, _incorrectas()).json()["aprobado"] is False
    assert _responder(client, _correctas()).json()["aprobado"] is True


def test_el_test_abre_y_cierra_la_evaluacion(client, alumno):
    client.get(f"/api/videos/{VIDEO}/test")
    assert almacen.evaluacion_abierta(alumno) == VIDEO
    _responder(client, _correctas())
    assert almacen.evaluacion_abierta(alumno) is None


def test_registra_el_evento_para_el_analizador(client, alumno):
    _responder(client, _incorrectas())
    eventos = almacen.datos_del_alumno(alumno)["ia_evento"]
    assert any(e["tipo"] == "test_previo" and e["valor"] == 0 for e in eventos)


@pytest.mark.parametrize("respuestas", [[0], [0, 0, 0, 0], [0, 0, 9], [-1, 0, 0]])
def test_respuestas_no_validas(client, alumno, respuestas):
    assert _responder(client, respuestas).status_code == 422


def test_video_inexistente(client, alumno):
    assert client.get("/api/videos/v99").status_code == 404
    assert client.get("/api/videos/v99/test").status_code == 404


def test_sin_sesion(client):
    assert client.get(f"/api/videos/{VIDEO}").status_code == 401
    assert client.get(f"/api/videos/{VIDEO}/test").status_code == 401
    assert _responder(client, [0, 0, 0]).status_code == 401


def test_ver_el_video_hasta_el_final_lo_completa(client, alumno):
    assert client.post(f"/api/videos/{VIDEO}/visto").json() == {"completado": True}
    assert client.post(f"/api/videos/{VIDEO}/visto").status_code == 200   # repetir no falla
    datos = client.get(f"/api/videos/{VIDEO}").json()
    assert datos["completado"] is True and datos["completado_via"] == "video"
    eventos = almacen.datos_del_alumno(alumno)["ia_evento"]
    assert sum(e["tipo"] == "video_completado" for e in eventos) == 1
    assert client.post("/api/videos/v99/visto").status_code == 404

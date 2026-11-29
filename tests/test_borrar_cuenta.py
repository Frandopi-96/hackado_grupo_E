"""Tests del borrado de cuenta (RGPD, derecho de supresión).

Se ejecutan dentro del contenedor del backend, contra la base de datos de Docker:
    docker compose exec backend python -m pytest tests -q -p no:cacheprovider
"""

import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db import conectar
from app.ia import almacen
from app.main import app

PASSWORD = "contrasena-segura-1"
PERFIL = {"nivel": "algo", "intereses": ["web"], "objetivo": "curiosidad",
          "disponibilidad_min": 15, "por_empresa": False}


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


def _alumno_con_datos(client) -> str:
    """Crea una cuenta con perfil y datos en la capa de IA. Devuelve su id."""
    r = client.post("/api/auth/registro", json={
        "nombre": "Ana", "apellidos": "Prueba", "email": _email(),
        "password": PASSWORD, "es_menor": False})
    assert r.status_code == 201
    client.post("/api/perfil", json=PERFIL)
    r = client.post("/api/ia/eventos", json={"eventos": [{"tipo": "video_completado", "video_id": "v01"}]})
    assert r.status_code == 200
    return _id_de(client)


def _id_de(client) -> str:
    # El id solo lo conoce el servidor: lo sacamos de la sesión activa.
    token = client.cookies.get("sesion")
    with conectar() as conn:
        fila = conn.execute("SELECT alumno_id FROM sesion WHERE token_hash = %s",
                            (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    return str(fila["alumno_id"])


def _borrar(client, password=PASSWORD):
    return client.request("DELETE", "/api/auth/cuenta", json={"password": password})


def test_borrar_cuenta_borra_todo(client):
    alumno_id = _alumno_con_datos(client)
    assert almacen.datos_del_alumno(alumno_id)["ia_evento"]

    assert _borrar(client).status_code == 204

    with conectar() as conn:
        for tabla, campo in [("alumno", "id"), ("perfil", "alumno_id"), ("sesion", "alumno_id")]:
            n = conn.execute(f"SELECT count(*) AS n FROM {tabla} WHERE {campo} = %s", (alumno_id,)).fetchone()["n"]
            assert n == 0, tabla
    assert all(not filas for filas in almacen.datos_del_alumno(alumno_id).values())


def test_tras_borrar_la_sesion_ya_no_vale(client):
    _alumno_con_datos(client)
    token = client.cookies.get("sesion")
    _borrar(client)
    client.cookies.set("sesion", token)
    assert client.get("/api/perfil").status_code == 401


def test_borrar_con_contrasena_incorrecta_no_borra(client):
    alumno_id = _alumno_con_datos(client)
    r = _borrar(client, password="otra-distinta")
    assert r.status_code == 403
    assert client.get("/api/perfil").status_code == 200
    assert almacen.datos_del_alumno(alumno_id)["ia_evento"]


def test_borrar_sin_sesion(client):
    assert _borrar(client).status_code == 401

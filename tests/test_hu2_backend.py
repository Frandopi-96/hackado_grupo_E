"""Contratos y aislamiento de HU2 con un Selector simulado, sin llamadas de pago."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.db import conectar
from app.catalogo import cursos_catalogo
from app.ia import catalogo as catalogo_ia
from app.hu2 import obtener_selector
from app.main import app


PERFIL = {
    "nivel": "nunca",
    "intereses": ["datos"],
    "objetivo": "empleo",
    "disponibilidad_min": 30,
    "por_empresa": False,
}


class SelectorFalso:
    def __init__(self, respuesta=None):
        self.llamadas = []
        self.respuesta = respuesta

    def generar(self, perfil, curso):
        self.llamadas.append((perfil, curso))
        if self.respuesta is not None:
            return self.respuesta
        avanzado = perfil["nivel"] == "otro_lenguaje"
        return {"sesiones": [
            {"dia": 1, "modulos": [
                {"id": 1, "tipo": "opcional" if avanzado else "recomendado", "motivo": "Repasa la base."},
                {"id": 2, "tipo": "recomendado", "motivo": "Practica el control de flujo."},
            ]},
            {"dia": 2, "modulos": [
                {"id": 3, "tipo": "recomendado", "motivo": "Organiza datos."},
                {"id": 4, "tipo": "recomendado", "motivo": "Aplica funciones."},
            ]},
        ]}


@pytest.fixture(scope="module", autouse=True)
def limpiar_cuentas():
    yield
    with conectar() as conn:
        conn.execute("DELETE FROM alumno WHERE email LIKE 'test-hu2-%%@ejemplo.com'")


@pytest.fixture
def entorno():
    selector = SelectorFalso()
    app.dependency_overrides[obtener_selector] = lambda: selector
    with TestClient(app) as client:
        yield client, selector
    app.dependency_overrides.clear()


def registrar(client, perfil=PERFIL):
    email = f"test-hu2-{uuid.uuid4().hex[:12]}@ejemplo.com"
    respuesta = client.post("/api/auth/registro", json={
        "nombre": "Alumno", "apellidos": "Prueba", "email": email,
        "password": "contrasena-segura-1", "es_menor": False,
    })
    assert respuesta.status_code == 201
    assert client.post("/api/perfil", json=perfil).status_code == 200
    return email


def inscribir(client):
    return client.post("/api/cursos/python-intro/inscripciones")


def test_hu2_requiere_sesion_y_perfil(entorno):
    client, selector = entorno
    assert client.get("/api/cursos").status_code == 401
    assert inscribir(client).status_code == 401
    assert client.get("/api/cursos/python-intro/itinerario").status_code == 401
    email = f"test-hu2-{uuid.uuid4().hex[:12]}@ejemplo.com"
    client.post("/api/auth/registro", json={
        "nombre": "Alumno", "apellidos": "Prueba", "email": email,
        "password": "contrasena-segura-1", "es_menor": False,
    })
    assert inscribir(client).status_code == 404
    assert selector.llamadas == []


def test_catalogo_e_inscripcion_persisten_por_alumno(entorno):
    client, selector = entorno
    email = registrar(client)
    cursos = client.get("/api/cursos").json()
    assert cursos["inscritos"] == []
    assert [c["id"] for c in cursos["disponibles"]] == ["python-intro"]
    assert inscribir(client).status_code == 201
    assert inscribir(client).status_code == 200
    cursos = client.get("/api/cursos").json()
    assert cursos["disponibles"] == []
    assert cursos["inscritos"][0]["progreso"] == 0
    assert client.post("/api/cursos/desconocido/inscripciones").status_code == 404
    assert selector.llamadas == []
    client.cookies.clear()
    assert client.post("/api/auth/login", json={
        "email": email, "password": "contrasena-segura-1",
    }).status_code == 200
    assert client.get("/api/cursos").json()["inscritos"][0]["id"] == "python-intro"


def test_itinerario_personalizado_se_valida_y_reutiliza(entorno):
    client, selector = entorno
    registrar(client)
    inscribir(client)
    primera = client.get("/api/cursos/python-intro/itinerario")
    segunda = client.get("/api/cursos/python-intro/itinerario")
    assert primera.status_code == segunda.status_code == 200
    assert primera.json() == segunda.json()
    assert len(selector.llamadas) == 1
    assert {m["id"] for s in primera.json()["sesiones"] for m in s["modulos"]} == {1, 2, 3, 4}
    assert all(m["motivo"] for s in primera.json()["sesiones"] for m in s["modulos"])
    perfil_enviado, curso_enviado = selector.llamadas[0]
    assert perfil_enviado == PERFIL
    assert not {"id", "nombre", "apellidos", "email", "password"} & set(perfil_enviado)
    assert set(curso_enviado) == {"id", "modulos"}


def test_sin_inscripcion_no_se_genera_itinerario(entorno):
    client, selector = entorno
    registrar(client)
    assert client.get("/api/cursos/python-intro/itinerario").status_code == 409
    assert selector.llamadas == []


def test_perfiles_y_alumnos_quedan_aislados(entorno):
    client, selector = entorno
    registrar(client)
    inscribir(client)
    principiante = client.get("/api/cursos/python-intro/itinerario").json()
    client.cookies.clear()
    registrar(client, {**PERFIL, "nivel": "otro_lenguaje"})
    assert client.get("/api/cursos").json()["inscritos"] == []
    inscribir(client)
    avanzado = client.get("/api/cursos/python-intro/itinerario").json()
    assert principiante != avanzado
    assert len(selector.llamadas) == 2


def test_cambiar_perfil_invalida_el_itinerario(entorno):
    client, selector = entorno
    registrar(client)
    inscribir(client)
    client.get("/api/cursos/python-intro/itinerario")
    assert client.post("/api/perfil", json={**PERFIL, "nivel": "otro_lenguaje"}).status_code == 200
    nuevo = client.get("/api/cursos/python-intro/itinerario")
    assert nuevo.status_code == 200
    assert len(selector.llamadas) == 2
    assert nuevo.json()["sesiones"][0]["modulos"][0]["tipo"] == "opcional"


def test_respuesta_del_selector_fuera_del_catalogo_no_se_guarda(entorno):
    client, selector = entorno
    registrar(client)
    inscribir(client)
    selector.respuesta = {"sesiones": [{"dia": 1, "modulos": [
        {"id": 999, "tipo": "recomendado", "motivo": "Inventado"},
    ]}]}
    assert client.get("/api/cursos/python-intro/itinerario").status_code == 502
    selector.respuesta = None
    assert client.get("/api/cursos/python-intro/itinerario").status_code == 200
    assert len(selector.llamadas) == 2


def test_error_del_planificador_no_expone_detalles(entorno):
    client, selector = entorno
    registrar(client)
    inscribir(client)
    def fallo(perfil, curso):
        raise RuntimeError("detalle interno privado")
    selector.generar = fallo
    respuesta = client.get("/api/cursos/python-intro/itinerario")
    assert respuesta.status_code == 503
    assert "detalle interno privado" not in respuesta.text


def test_el_catalogo_de_hu2_es_el_del_proyecto():
    """Un solo catálogo: el de datos/catalogo.json que usan la IA y el test previo (HU4)."""
    curso = cursos_catalogo()[0]
    real = catalogo_ia.cursos()[0]
    assert curso.id == real["id"]
    assert [m.id for m in curso.modulos] == [m["id"] for m in real["modulos"]]


@pytest.fixture
def con_selector_ia(monkeypatch):
    """El Selector de IA de verdad, en modo simulado: sin red ni coste."""
    monkeypatch.setenv("IA_MODO", "simulado")
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("nivel", ["nunca", "algo", "otro_lenguaje"])
def test_el_itinerario_sale_del_selector_de_ia(con_selector_ia, nivel):
    client = con_selector_ia
    registrar(client, {**PERFIL, "nivel": nivel})
    inscribir(client)
    r = client.get("/api/cursos/python-intro/itinerario")
    assert r.status_code == 200
    sesiones = r.json()["sesiones"]
    assert [s["dia"] for s in sesiones] == list(range(1, len(sesiones) + 1))
    modulos = [m for s in sesiones for m in s["modulos"]]
    assert sorted(m["id"] for m in modulos) == [m.id for m in cursos_catalogo()[0].modulos]
    videos = [v for m in modulos for v in m["videos"]]
    assert [v["id"] for v in videos] == [v["id"] for v in catalogo_ia.videos("python-intro")]
    if nivel == "nunca":
        assert all(v["tipo"] == "recomendado" for v in videos)

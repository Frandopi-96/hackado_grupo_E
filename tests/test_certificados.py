"""Tests de los certificados verificables (JWT EdDSA, PDF con QR, verificación y revocación).

Se ejecutan dentro del contenedor del backend, contra la base de datos de Docker y con la
clave de claves/ montada (scripts/generar_claves_certificado.py):
    docker compose exec backend python -m pytest tests -q -p no:cacheprovider
"""

import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app import certificados, evaluacion
from app.db import conectar
from app.ia import catalogo
from app.main import app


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


def _registrar(client, es_menor=False) -> str:
    r = client.post("/api/auth/registro", json={
        "nombre": "Ana", "apellidos": "Prueba", "email": _email(),
        "password": "contrasena-segura-1", "es_menor": es_menor})
    assert r.status_code == 201
    return r.json()["id"]


def _completar(alumno_id, test_final=True):
    """Todos los vídeos vistos y, si test_final, el test final aprobado."""
    curso_id = catalogo.curso()["id"]
    evaluacion.asegurar_tablas()
    with conectar() as conn:
        for v in catalogo.videos(curso_id):
            conn.execute("INSERT INTO video_completado (alumno_id, video_id, via) VALUES (%s, %s, 'video')",
                         (alumno_id, v["id"]))
        if test_final:
            conn.execute("""INSERT INTO test_final (alumno_id, curso_id, preguntas, aciertos, aprobado)
                            VALUES (%s, %s, '[]', 12, true)""", (alumno_id, curso_id))


@pytest.fixture
def emitido(client) -> dict:
    _completar(_registrar(client))
    r = client.post("/api/certificados/emitir", json={})
    assert r.status_code == 201, r.text
    return r.json()


def test_no_emite_sin_test_final_aprobado(client):
    _completar(_registrar(client), test_final=False)
    r = client.post("/api/certificados/emitir", json={})
    assert r.status_code == 409
    assert "test final" in r.json()["detail"]


def test_no_emite_a_menores(client):
    _completar(_registrar(client, es_menor=True))
    assert client.post("/api/certificados/emitir", json={}).status_code == 409


def test_emitir_requiere_sesion_y_no_acepta_otro_alumno(client):
    assert TestClient(app).post("/api/certificados/emitir", json={}).status_code == 401
    _registrar(client)
    r = client.post("/api/certificados/emitir", json={"alumno_id": str(uuid.uuid4())})
    assert r.status_code == 422


def test_emite_jwt_valido_con_el_payload_acordado(client, emitido):
    r = client.get("/api/verificar", params={"t": emitido["jwt"]}).json()
    assert r["valido"] is True
    d = r["datos"]
    assert d["jti"] == emitido["id"] and d["nombre"] == "Ana Prueba"
    assert set(d) == {"jti", "nombre", "curso", "fecha_emision"}  # sin caducidad ni más datos
    # Emitir otra vez devuelve el mismo certificado
    assert client.post("/api/certificados/emitir", json={}).json()["id"] == emitido["id"]


def test_jwt_manipulado_no_es_valido(client, emitido):
    cab, carga, firma = emitido["jwt"].split(".")
    i = len(carga) // 2
    malo = ".".join([cab, carga[:i] + ("B" if carga[i] != "B" else "C") + carga[i + 1:], firma])
    assert client.get("/api/verificar", params={"t": malo}).json()["valido"] is False
    pagina = client.get("/verificar", params={"t": malo})
    assert pagina.status_code == 400 and "no válido o manipulado" in pagina.text


def test_paginas_de_verificacion(client, emitido):
    larga = client.get("/verificar", params={"t": emitido["jwt"]})
    corta = client.get(f"/verificar/{emitido['id']}")
    assert larga.status_code == corta.status_code == 200
    assert "Certificado válido" in corta.text and "Ana Prueba" in corta.text
    assert client.get("/verificar/ZZZZ-ZZZZ").status_code == 404


def test_revocado_no_es_valido(client, emitido):
    with conectar() as conn:
        assert certificados.revocar(conn, emitido["id"], "prueba")
    r = client.get("/api/verificar", params={"t": emitido["jwt"]}).json()
    assert r["valido"] is False and "revocado" in r["motivo"]


def test_pdf_solo_para_su_alumno(client, emitido):
    r = client.get(f"/api/certificados/{emitido['id']}/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    with TestClient(app) as otro:
        _registrar(otro)
        assert otro.get(f"/api/certificados/{emitido['id']}/pdf").status_code == 404


def test_url_linkedin(emitido):
    q = parse_qs(urlparse(emitido["url_linkedin"]).query)
    assert q["startTask"] == ["CERTIFICATION_NAME"]
    assert q["certId"] == [emitido["id"]] and q["organizationName"] == ["480 Academy"]
    assert q["certUrl"] == [f"{certificados.base_url()}/verificar/{emitido['id']}"]
    assert q["name"] == [catalogo.curso()["titulo"]]


def test_clave_publica_expuesta(client):
    r = client.get("/.well-known/certificados-pubkey")
    assert r.status_code == 200 and "BEGIN PUBLIC KEY" in r.text


def test_qr_del_pdf_apunta_a_la_url_corta(client, emitido, monkeypatch):
    usada = {}
    original = certificados.generar_pdf

    def espia(datos, url_qr):
        usada["url"] = url_qr
        return original(datos, url_qr)
    monkeypatch.setattr(certificados, "generar_pdf", espia)
    assert client.get(f"/api/certificados/{emitido['id']}/pdf").status_code == 200
    assert usada["url"] == f"{certificados.base_url()}/verificar/{emitido['id']}"

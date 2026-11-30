"""Reto obligatorio por módulo y test final del curso.

- Cada módulo tiene UN mini reto (el del último vídeo del módulo con reto). El módulo no
  cuenta como completado hasta aprobarlo (nota >= 5), aunque sea opcional en el itinerario.
- Con los 4 módulos completados se desbloquea el test final: una pregunta por vídeo, sacada
  del test previo del catálogo, corregida en el servidor con código. Aprobarlo (70 %) lleva
  a la cima y da la insignia.

Se ejecutan dentro del contenedor del backend, contra PostgreSQL, en modo simulado (0 €).
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app import evaluacion
from app.db import conectar
from app.ia import catalogo
from app.main import app

CURSO = "python-intro"
PASSWORD = "contrasena-segura-1"


@pytest.fixture(scope="module", autouse=True)
def limpiar_cuentas_de_prueba():
    yield
    with conectar() as conn:
        conn.execute("DELETE FROM alumno WHERE email LIKE 'test-%%@ejemplo.com'")


@pytest.fixture(autouse=True)
def ia_simulada(monkeypatch):
    monkeypatch.setenv("IA_MODO", "simulado")
    monkeypatch.delenv("SCW_SECRET_KEY", raising=False)


@pytest.fixture
def client():
    with TestClient(app) as c:
        r = c.post("/api/auth/registro", json={
            "nombre": "Ana", "apellidos": "Prueba", "email": f"test-{uuid.uuid4().hex[:12]}@ejemplo.com",
            "password": PASSWORD, "es_menor": False})
        assert r.status_code == 201
        c.alumno_id = r.json()["id"]
        yield c


def _modulos() -> list[dict]:
    return catalogo.curso(CURSO)["modulos"]


def _videos(modulo_id: int) -> list[str]:
    return [v["id"] for v in _modulos()[modulo_id - 1]["videos"]]


def _ver(alumno_id: str, videos: list[str]) -> None:
    with conectar() as conn:
        for v in videos:
            conn.execute("""INSERT INTO video_completado (alumno_id, video_id, via) VALUES (%s, %s, 'video')
                            ON CONFLICT DO NOTHING""", (alumno_id, v))


def _progreso(c) -> dict:
    r = c.get(f"/api/cursos/{CURSO}/progreso")
    assert r.status_code == 200, r.text
    return r.json()


def _reto(c, modulo_id: int, respuesta: str):
    return c.post(f"/api/cursos/{CURSO}/modulos/{modulo_id}/reto", json={"respuesta": respuesta})


def _solucion(modulo_id: int) -> str:
    """Solución de referencia, alargada: el Examinador simulado aprueba las respuestas largas."""
    solucion = evaluacion.reto_de_modulo(_modulos()[modulo_id - 1])["mini_reto"]["solucion_referencia"]
    return solucion + "\n# " + "explico paso a paso lo que hace cada línea del programa " * 10


# ---------- Un reto por módulo ----------

def test_cada_modulo_tiene_un_solo_reto_el_de_su_ultimo_video_con_reto():
    for m in _modulos():
        video = evaluacion.reto_de_modulo(m)
        assert video is not None, f"el módulo {m['id']} no tiene mini reto"
        con_reto = [v["id"] for v in m["videos"] if v.get("mini_reto")]
        assert video["id"] == con_reto[-1]


def test_ver_los_videos_no_completa_el_modulo_sin_el_reto(client):
    _ver(client.alumno_id, _videos(1))
    datos = _progreso(client)
    m1 = datos["modulos"][0]
    assert m1["estado"] == "actual" and m1["reto_aprobado"] is False
    assert m1["reto_video_id"] == evaluacion.reto_de_modulo(_modulos()[0])["id"]
    assert not next(o for o in datos["objetos"] if o["modulo"] == 1)["desbloqueado"]


def test_aprobar_el_reto_completa_el_modulo(client):
    _ver(client.alumno_id, _videos(1))
    r = _reto(client, 1, _solucion(1))
    assert r.status_code == 200, r.text
    assert r.json()["aprobado"] is True and r.json()["modulo_completado"] is True
    datos = _progreso(client)
    assert datos["modulos"][0]["estado"] == "completado" and datos["modulos"][0]["reto_aprobado"] is True
    assert datos["modulo_actual"] == 2


def test_un_reto_suspendido_no_cuenta(client):
    _ver(client.alumno_id, _videos(1))
    r = _reto(client, 1, "no lo sé")
    assert r.status_code == 200 and r.json()["aprobado"] is False
    assert _progreso(client)["modulos"][0]["estado"] == "actual"


def test_el_reto_tambien_es_obligatorio_en_un_modulo_opcional(client, monkeypatch):
    from app import progreso
    monkeypatch.setattr(progreso, "_videos_opcionales", lambda *a, **k: set(_videos(1)))
    assert _progreso(client)["modulos"][0]["estado"] == "actual"       # sin reto, no se salta
    _reto(client, 1, _solucion(1))
    m1 = _progreso(client)["modulos"][0]
    assert m1["estado"] == "completado" and m1["saltado"] is True      # saltado: sin objeto


def test_el_reto_de_un_modulo_inexistente_da_404(client):
    assert _reto(client, 99, "x").status_code == 404


def test_el_reto_exige_sesion():
    with TestClient(app) as c:
        assert _reto(c, 1, "x").status_code == 401


# ---------- Test final ----------

def _completar_modulos(c) -> None:
    _ver(c.alumno_id, [v for m in _modulos() for v in _videos(m["id"])])
    with conectar() as conn:
        for m in _modulos():
            conn.execute("""INSERT INTO reto_modulo (alumno_id, curso_id, modulo_id, nota) VALUES (%s, %s, %s, 10)
                            ON CONFLICT DO NOTHING""", (c.alumno_id, CURSO, m["id"]))


def _correctas(preguntas: list[dict]) -> list[int]:
    todas = {p["enunciado"]: p["correcta"] for v in catalogo.videos(CURSO) for p in v.get("test_previo") or []}
    return [todas[p["enunciado"]] for p in preguntas]


def test_el_test_final_esta_bloqueado_hasta_completar_los_modulos(client):
    r = client.get(f"/api/cursos/{CURSO}/test-final")
    assert r.status_code == 409
    datos = _progreso(client)
    assert datos["test_final"] == {"desbloqueado": False, "aprobado": False}


def test_el_test_final_tiene_una_pregunta_por_video_y_sin_respuestas(client):
    _completar_modulos(client)
    datos = _progreso(client)
    assert set(m["estado"] for m in datos["modulos"]) == {"completado"}
    assert datos["insignia"] is False                                   # la cima es el test final
    assert datos["test_final"]["desbloqueado"] is True
    r = client.get(f"/api/cursos/{CURSO}/test-final")
    assert r.status_code == 200
    preguntas = r.json()["preguntas"]
    assert len(preguntas) == len(catalogo.videos(CURSO))
    assert all(set(p) == {"enunciado", "opciones", "video"} for p in preguntas)
    assert r.json()["aciertos_para_aprobar"] == 9


def test_aprobar_el_test_final_da_la_cima_y_la_insignia(client):
    _completar_modulos(client)
    preguntas = client.get(f"/api/cursos/{CURSO}/test-final").json()["preguntas"]
    respuestas = _correctas(preguntas)
    respuestas[0] = (respuestas[0] + 1) % len(preguntas[0]["opciones"])  # 11 de 12
    r = client.post(f"/api/cursos/{CURSO}/test-final", json={"respuestas": respuestas})
    assert r.status_code == 200
    assert r.json()["aprobado"] is True and r.json()["aciertos"] == len(preguntas) - 1
    datos = _progreso(client)
    assert datos["insignia"] is True and datos["test_final"]["aprobado"] is True


def test_con_8_de_12_se_suspende_y_se_puede_repetir(client):
    _completar_modulos(client)
    preguntas = client.get(f"/api/cursos/{CURSO}/test-final").json()["preguntas"]
    respuestas = _correctas(preguntas)
    for i in range(4):
        respuestas[i] = (respuestas[i] + 1) % len(preguntas[i]["opciones"])
    r = client.post(f"/api/cursos/{CURSO}/test-final", json={"respuestas": respuestas}).json()
    assert r["aprobado"] is False and r["aciertos"] == 8
    assert "correctas" not in r                                         # suspendido: sin soluciones
    assert _progreso(client)["insignia"] is False
    assert client.get(f"/api/cursos/{CURSO}/test-final").status_code == 200


def test_no_se_puede_corregir_un_test_final_que_no_se_ha_abierto(client):
    _completar_modulos(client)
    r = client.post(f"/api/cursos/{CURSO}/test-final", json={"respuestas": [0] * 12})
    assert r.status_code == 409


def test_durante_el_test_final_el_profesor_no_responde(client):
    _completar_modulos(client)
    assert client.post("/api/perfil", json={"nivel": "algo", "intereses": ["web"], "objetivo": "curiosidad",
                                            "disponibilidad_min": 15, "por_empresa": False}).status_code == 200
    client.get(f"/api/cursos/{CURSO}/test-final")
    r = client.post("/api/ia/profesor", json={"duda": "¿qué es una lista?", "video_id": "v01"}).json()
    assert r["motivo"] == "en_examen"


def test_borrar_la_cuenta_borra_retos_y_test_final(client):
    _completar_modulos(client)
    client.get(f"/api/cursos/{CURSO}/test-final")
    assert client.request("DELETE", "/api/auth/cuenta", json={"password": PASSWORD}).status_code == 204
    with conectar() as conn:
        for tabla in ("reto_modulo", "test_final"):
            n = conn.execute(f"SELECT count(*) AS n FROM {tabla} WHERE alumno_id = %s", (client.alumno_id,)).fetchone()["n"]
            assert n == 0, tabla


def _progreso_en_mis_cursos(c) -> int:
    datos = c.get("/api/cursos").json()
    return next(x["progreso"] for x in datos["inscritos"] if x["id"] == CURSO)


def test_la_barra_de_mis_cursos_sigue_el_progreso_real(client):
    """Antes leía inscripcion.progreso, que nadie actualizaba: siempre 0 %."""
    assert client.post("/api/perfil", json={"nivel": "algo", "intereses": ["web"], "objetivo": "curiosidad",
                                            "disponibilidad_min": 15, "por_empresa": False}).status_code == 200
    assert client.post(f"/api/cursos/{CURSO}/inscripciones").status_code in (200, 201)
    assert _progreso_en_mis_cursos(client) == 0
    _ver(client.alumno_id, _videos(1))
    _reto(client, 1, _solucion(1))
    assert _progreso_en_mis_cursos(client) == 20          # 1 de 5 pasos: 4 módulos y el test final
    _completar_modulos(client)
    assert _progreso_en_mis_cursos(client) == 80

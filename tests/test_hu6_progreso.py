"""Tests de la HU6 (backend): montaña, progreso y recompensas.

Se ejecutan dentro del contenedor del backend, contra la base de datos de Docker:
    docker compose exec backend python -m pytest tests -q -p no:cacheprovider

El progreso se calcula a partir de video_completado (HU4). Para no depender de la HU3,
que aún no existe, los tests insertan esas filas directamente, salvo el test de
extremo a extremo, que aprueba los tests previos de la HU4.
"""

import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient

from app import evaluacion, progreso
from app.db import conectar
from app.ia import catalogo
from app.main import app

CURSO = "python-intro"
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


@pytest.fixture(autouse=True)
def ia_simulada(monkeypatch):
    # Ningún test de la HU6 debe llamar a la IA real (ni gastar).
    monkeypatch.setenv("IA_MODO", "simulado")
    monkeypatch.delenv("SCW_SECRET_KEY", raising=False)


def _registrar(client: TestClient, nombre="Ana") -> str:
    """Crea un alumno con sesión en `client`. Devuelve su id."""
    r = client.post("/api/auth/registro", json={
        "nombre": nombre, "apellidos": "Prueba", "email": _email(),
        "password": PASSWORD, "es_menor": False})
    assert r.status_code == 201
    return r.json()["id"]


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def alumno(client) -> str:
    return _registrar(client)


def _modulos() -> list[dict]:
    return catalogo.curso(CURSO)["modulos"]


def _videos(modulo_id: int) -> list[str]:
    return [v["id"] for v in _modulos()[modulo_id - 1]["videos"]]


def _completar(alumno_id: str, videos: list[str], via: str = "video") -> None:
    with conectar() as conn:
        for v in videos:
            conn.execute(
                """INSERT INTO video_completado (alumno_id, video_id, via) VALUES (%s, %s, %s)
                   ON CONFLICT DO NOTHING""",
                (alumno_id, v, via))


def _aprobar_reto(alumno_id: str, *modulos: int) -> None:
    """Reto obligatorio del módulo (evaluacion.py): sin él, el módulo no se completa."""
    evaluacion.asegurar_tablas()
    with conectar() as conn:
        for m in modulos:
            conn.execute("""INSERT INTO reto_modulo (alumno_id, curso_id, modulo_id, nota) VALUES (%s, %s, %s, 10)
                            ON CONFLICT DO NOTHING""", (alumno_id, CURSO, m))


def _aprobar_test_final(alumno_id: str) -> None:
    """La cima y la insignia llegan al aprobar el test final (evaluacion.py)."""
    evaluacion.asegurar_tablas()
    with conectar() as conn:
        conn.execute("""INSERT INTO test_final (alumno_id, curso_id, preguntas, aciertos, aprobado, corregido_en)
                        VALUES (%s, %s, '[]', 12, true, now())""", (alumno_id, CURSO))


def _progreso(client) -> dict:
    r = client.get(f"/api/cursos/{CURSO}/progreso")
    assert r.status_code == 200, r.text
    return r.json()


def _estados(datos: dict) -> list[str]:
    return [m["estado"] for m in datos["modulos"]]


def _objetos(datos: dict) -> dict:
    return {o["id"]: o for o in datos["objetos"]}


def _equipar(client, objeto: str, equipado: bool = True):
    return client.post("/api/personaje/equipar", json={"objeto": objeto, "equipado": equipado})


# ---------- Sesión y curso ----------

def test_sin_sesion(client):
    assert client.get(f"/api/cursos/{CURSO}/progreso").status_code == 401
    assert _equipar(client, "botas").status_code == 401


def test_curso_inexistente(client, alumno):
    assert client.get("/api/cursos/no-existe/progreso").status_code == 404


# ---------- Estados de la montaña ----------

def test_alumno_nuevo_empieza_en_el_modulo_1(client, alumno):
    datos = _progreso(client)
    n = len(_modulos())
    assert datos["curso_id"] == CURSO
    assert _estados(datos) == ["actual"] + ["bloqueado"] * (n - 1)
    assert datos["modulo_actual"] == 1
    assert datos["insignia"] is False
    assert all(not o["desbloqueado"] and not o["equipado"] for o in datos["objetos"])
    assert datos["modulos"][0]["videos_completados"] == 0
    assert datos["modulos"][0]["videos_total"] == len(_videos(1))


def test_objetos_salen_de_recompensas_del_catalogo(client, alumno):
    recompensas = catalogo.catalogo()["recompensas"]
    datos = _progreso(client)
    assert [(o["id"], o["nombre"], o["modulo"]) for o in datos["objetos"]] == \
        [(r["objeto"], r["nombre"], r["modulo"]) for r in recompensas]


def test_modulo_a_medias_sigue_actual(client, alumno):
    _completar(alumno, _videos(1)[:1])
    datos = _progreso(client)
    assert datos["modulos"][0]["estado"] == "actual"
    assert datos["modulos"][0]["videos_completados"] == 1
    assert not _objetos(datos)["botas"]["desbloqueado"]


def test_completar_modulo_1_desbloquea_botas_sin_equipar(client, alumno):
    # Mezcla de vías: da igual cómo se completó cada vídeo
    vids = _videos(1)
    _completar(alumno, vids[:1], via="test")
    _completar(alumno, vids[1:], via="video")
    _aprobar_reto(alumno, 1)
    datos = _progreso(client)
    assert _estados(datos)[:2] == ["completado", "actual"]
    assert datos["modulo_actual"] == 2
    botas = _objetos(datos)["botas"]
    assert botas["desbloqueado"] is True and botas["equipado"] is False
    assert not _objetos(datos)["camiseta"]["desbloqueado"]


def test_modulo_posterior_hecho_sigue_bloqueado_hasta_completar_el_actual(client, alumno):
    _completar(alumno, _videos(1) + _videos(3))
    _aprobar_reto(alumno, 1, 3)
    datos = _progreso(client)
    assert _estados(datos) == ["completado", "actual", "bloqueado", "bloqueado"]
    assert not _objetos(datos)["gorro"]["desbloqueado"]
    # Al terminar el módulo 2, sube dos paradas de golpe
    _completar(alumno, _videos(2))
    _aprobar_reto(alumno, 2)
    datos = _progreso(client)
    assert _estados(datos) == ["completado", "completado", "completado", "actual"]
    assert _objetos(datos)["gorro"]["desbloqueado"]


def test_curso_completo_da_la_insignia_y_todos_los_objetos(client, alumno):
    _completar(alumno, [v for m in _modulos() for v in _videos(m["id"])])
    _aprobar_reto(alumno, *[m["id"] for m in _modulos()])
    datos = _progreso(client)
    assert set(_estados(datos)) == {"completado"}
    assert datos["modulo_actual"] is None
    assert datos["insignia"] is False            # falta el test final
    _aprobar_test_final(alumno)
    datos = _progreso(client)
    assert datos["insignia"] is True
    assert all(o["desbloqueado"] for o in datos["objetos"])


def test_extremo_a_extremo_con_el_test_previo_de_la_hu4(client, alumno):
    for v in _videos(1):
        correctas = [p["correcta"] for p in catalogo.video(v)["test_previo"]]
        client.get(f"/api/videos/{v}/test")
        assert client.post(f"/api/videos/{v}/test", json={"respuestas": correctas}).json()["aprobado"]
    _aprobar_reto(alumno, 1)
    datos = _progreso(client)
    assert datos["modulos"][0]["estado"] == "completado"
    assert _objetos(datos)["botas"]["desbloqueado"]


# ---------- Itinerario: módulos y vídeos opcionales (MONTANA §7.3) ----------

def test_modulo_opcional_saltado_cuenta_pero_no_da_objeto(client, alumno, monkeypatch):
    monkeypatch.setattr(progreso, "_videos_opcionales", lambda *a, **k: set(_videos(1)))
    _aprobar_reto(alumno, 1)                     # el reto es obligatorio también en un módulo opcional
    datos = _progreso(client)
    m1 = datos["modulos"][0]
    assert m1["estado"] == "completado" and m1["saltado"] is True
    assert datos["modulo_actual"] == 2
    assert not _objetos(datos)["botas"]["desbloqueado"]
    assert _equipar(client, "botas").status_code == 409


def test_modulo_opcional_hecho_si_da_objeto(client, alumno, monkeypatch):
    monkeypatch.setattr(progreso, "_videos_opcionales", lambda *a, **k: set(_videos(1)))
    _completar(alumno, _videos(1))
    _aprobar_reto(alumno, 1)
    datos = _progreso(client)
    assert datos["modulos"][0]["saltado"] is False
    assert _objetos(datos)["botas"]["desbloqueado"]


def test_ultimo_modulo_opcional_saltado_da_insignia_sin_mochila(client, alumno, monkeypatch):
    ultimo = _modulos()[-1]["id"]
    monkeypatch.setattr(progreso, "_videos_opcionales", lambda *a, **k: set(_videos(ultimo)))
    _completar(alumno, [v for m in _modulos()[:-1] for v in _videos(m["id"])])
    _aprobar_reto(alumno, *[m["id"] for m in _modulos()])
    _aprobar_test_final(alumno)
    datos = _progreso(client)
    assert datos["insignia"] is True
    assert not _objetos(datos)["mochila"]["desbloqueado"]


def test_video_opcional_del_itinerario_real_no_bloquea_el_modulo(client, alumno):
    # Itinerario de la HU2 en modo simulado: a quien ha programado algo le marca opcionales dos vídeos.
    assert client.post("/api/perfil", json=PERFIL | {"nivel": "algo"}).status_code == 200
    plan = client.post("/api/ia/itinerario", json={"curso_id": CURSO}).json()
    m1 = next(m for m in plan["modulos"] if m["modulo_id"] == 1)
    opcionales = {v["video_id"] for v in m1["videos"] if v["estado"] == "opcional"}
    if not opcionales or len(opcionales) == len(m1["videos"]):
        pytest.skip("El itinerario en caché no tiene un vídeo opcional suelto en el módulo 1")
    _completar(alumno, [v for v in _videos(1) if v not in opcionales])
    _aprobar_reto(alumno, 1)
    datos = _progreso(client)
    assert datos["modulos"][0]["estado"] == "completado"
    assert datos["modulos"][0]["saltado"] is False
    assert _objetos(datos)["botas"]["desbloqueado"]


def test_sin_itinerario_no_hay_opcionales(client, alumno):
    # Sin perfil ni itinerario en caché: todo cuenta como recomendado y no falla.
    datos = _progreso(client)
    assert datos["modulos"][0]["estado"] == "actual"


# ---------- Equipar ----------

def test_equipar_y_quitar_un_objeto_desbloqueado(client, alumno):
    _completar(alumno, _videos(1))
    _aprobar_reto(alumno, 1)
    r = _equipar(client, "botas")
    assert r.status_code == 200
    assert r.json() == {"objeto": "botas", "equipado": True, "equipados": ["botas"]}
    assert _objetos(_progreso(client))["botas"]["equipado"] is True

    r = _equipar(client, "botas", False)
    assert r.status_code == 200 and r.json()["equipados"] == []
    assert _objetos(_progreso(client))["botas"]["equipado"] is False


def test_no_se_puede_equipar_un_objeto_bloqueado(client, alumno):
    r = _equipar(client, "camiseta")
    assert r.status_code == 409
    assert "módulo 2" in r.json()["detail"]
    assert _objetos(_progreso(client))["camiseta"]["equipado"] is False


def test_equipado_guardado_pero_bloqueado_no_se_muestra(client, alumno):
    # Puede pasar si cambia el catálogo o el itinerario: nunca se enseña un objeto bloqueado.
    client.get(f"/api/cursos/{CURSO}/progreso")  # crea la tabla si hace falta
    with conectar() as conn:
        conn.execute("INSERT INTO personaje_objeto (alumno_id, objeto, equipado) VALUES (%s, 'camiseta', true)",
                     (alumno,))
    assert _objetos(_progreso(client))["camiseta"]["equipado"] is False
    _completar(alumno, _videos(1))
    _aprobar_reto(alumno, 1)
    assert _equipar(client, "botas").json()["equipados"] == ["botas"]


def test_quitar_un_objeto_bloqueado_no_falla(client, alumno):
    assert _equipar(client, "gorro", False).status_code == 200


@pytest.mark.parametrize("cuerpo", [
    {"objeto": "espada", "equipado": True},
    {"objeto": "botas"},
    {"objeto": "botas", "equipado": True, "alumno_id": str(uuid.uuid4())},
    {"objeto": "x" * 200, "equipado": True},
])
def test_peticion_de_equipar_no_valida(client, alumno, cuerpo):
    _completar(alumno, _videos(1))
    assert client.post("/api/personaje/equipar", json=cuerpo).status_code == 422


# ---------- Aislamiento entre alumnos y privacidad ----------

def test_cada_alumno_ve_solo_su_progreso_y_sus_objetos():
    with TestClient(app) as a, TestClient(app) as b:
        id_a = _registrar(a, "Ana")
        _registrar(b, "Bea")
        _completar(id_a, _videos(1))
        _aprobar_reto(id_a, 1)
        assert _equipar(a, "botas").status_code == 200

        datos_b = _progreso(b)
        assert datos_b["modulos"][0]["estado"] == "actual"
        assert not _objetos(datos_b)["botas"]["desbloqueado"]
        assert not _objetos(datos_b)["botas"]["equipado"]
        # B no puede equipar con el progreso de A
        assert _equipar(b, "botas").status_code == 409
        # Y A sigue igual
        assert _objetos(_progreso(a))["botas"]["equipado"] is True


def test_la_respuesta_no_tiene_datos_personales(client):
    email = _email()
    r = client.post("/api/auth/registro", json={
        "nombre": "Nombreunico", "apellidos": "Apellidounico", "email": email,
        "password": PASSWORD, "es_menor": True})
    alumno_id = r.json()["id"]
    _completar(alumno_id, _videos(1))
    textos = [client.get(f"/api/cursos/{CURSO}/progreso").text, _equipar(client, "botas").text]
    for texto in textos:
        for dato in (alumno_id, "Nombreunico", "Apellidounico", email, "es_menor"):
            assert dato not in texto


def test_borrar_la_cuenta_borra_el_personaje(client, alumno):
    _completar(alumno, _videos(1))
    _aprobar_reto(alumno, 1)
    assert _equipar(client, "botas").status_code == 200
    assert client.request("DELETE", "/api/auth/cuenta", json={"password": PASSWORD}).status_code == 204
    with conectar() as conn:
        for tabla in ("personaje_objeto", "video_completado"):
            n = conn.execute(f"SELECT count(*) AS n FROM {tabla} WHERE alumno_id = %s", (alumno,)).fetchone()["n"]
            assert n == 0, tabla


def test_sesion_caducada_o_falsa_no_entra(client, alumno):
    client.cookies.set("sesion", hashlib.sha256(b"inventada").hexdigest())
    assert client.get(f"/api/cursos/{CURSO}/progreso").status_code == 401


# ---------- Reglas del modelo de respuesta (MONTANA §7.3) ----------

def _modelo(estados, insignia=False, objetos=()):
    return {
        "curso_id": CURSO,
        "modulos": [{"id": i + 1, "titulo": f"M{i + 1}", "estado": e, "saltado": False,
                     "videos_completados": 0, "videos_total": 3} for i, e in enumerate(estados)],
        "modulo_actual": next((i + 1 for i, e in enumerate(estados) if e == "actual"), None),
        "objetos": list(objetos),
        "insignia": insignia,
    }


@pytest.mark.parametrize("estados", [
    ["actual", "actual", "bloqueado"],
    ["bloqueado", "completado", "actual"],
    ["completado", "bloqueado", "actual"],
    ["completado", "completado", "bloqueado"],
])
def test_modelo_rechaza_secuencias_incoherentes(estados):
    with pytest.raises(ValueError):
        progreso.ProgresoOut.model_validate(_modelo(estados))


def test_modelo_rechaza_insignia_sin_cima_y_equipado_sin_desbloquear():
    with pytest.raises(ValueError):
        progreso.ProgresoOut.model_validate(_modelo(["completado", "actual"], insignia=True))
    with pytest.raises(ValueError):
        progreso.ProgresoOut.model_validate(_modelo(["actual", "bloqueado"], objetos=[
            {"id": "botas", "nombre": "Botas", "modulo": 1, "desbloqueado": False, "equipado": True}]))

"""Tests de arquitectura: convierten reglas de AGENTS.md (§3 y §7) en sensores.

"Lo que se puede comprobar, no se pide: se comprueba." Estas reglas estaban escritas
como texto; aquí fallan si alguien (persona o agente) las rompe.
"""

import json
import re
from pathlib import Path

import pytest

import app as paquete_app
from app.ia import cliente, config
from app.ia.agentes import analizador, examinador, profesor, selector

pytestmark = pytest.mark.anyio

APP = Path(paquete_app.__file__).resolve().parent
FRONTEND = APP.parents[1] / "frontend"  # en Docker no se monta: el test lo omite
CANARIO_ID = "alumno-canario-7f3e9b"
DATOS_PERSONALES = "Me llamo Lucía Fernández, mi email es lucia.fdez@gmail.com y mi móvil 612 345 678"
FUGAS = ["Lucía", "Fernández", "lucia.fdez@gmail.com", "612 345 678", CANARIO_ID]


def _python(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def test_solo_el_cliente_y_el_transcriptor_salen_a_la_red():
    """Una única puerta de salida hacia la IA: cliente.py (y el Transcriptor, que sube
    audio del catálogo, nunca datos de alumnos)."""
    permitidos = {APP / "ia" / "cliente.py", APP / "ia" / "agentes" / "transcriptor.py"}
    infractores = [str(p.relative_to(APP)) for p in (APP / "ia").rglob("*.py")
                   if re.search(r"^\s*(import|from)\s+(httpx|requests|urllib|aiohttp|openai)\b",
                                _python(p), re.M) and p not in permitidos]
    assert not infractores, f"Estos módulos llaman a la red sin pasar por cliente.py: {infractores}"


def test_el_frontend_nunca_llama_directamente_a_la_ia():
    """AGENTS.md §3: el frontend habla solo con /api; nunca con Scaleway ni con su clave."""
    ficheros = [p for raiz in (APP, FRONTEND) if raiz.exists() for p in raiz.rglob("*") if p.suffix in (".html", ".js")]
    for f in ficheros:
        texto = f.read_text(encoding="utf-8")
        for prohibido in ("api.scaleway.ai", "SCW_SECRET_KEY"):
            assert prohibido not in texto, f"{f.name} contiene {prohibido}"


def test_la_ia_no_toca_la_base_de_datos_del_alumno():
    """La capa de IA no lee nombres, emails ni contraseñas: solo usa auth.alumno_actual (id) y
    perfil.leer_perfil (respuestas del formulario) a través del router. Solo almacen.py habla
    con PostgreSQL, y solo con sus propias tablas ia_*."""
    for p in (APP / "ia").rglob("*.py"):
        if p.name == "almacen.py":
            continue
        codigo = _python(p)
        assert "psycopg" not in codigo and "from ..db" not in codigo, f"{p.name} accede a PostgreSQL"
    almacen = _python(APP / "ia" / "almacen.py")
    tablas = set(re.findall(r"\b(?:FROM|INTO|UPDATE|JOIN|TABLE(?: IF NOT EXISTS)?)\s+([a-z_{}]+)", almacen))
    ajenas = {t for t in tablas if not t.startswith("ia_") and t not in {"{t}", "t"}}
    assert not ajenas, f"almacen.py toca tablas que no son de la IA: {ajenas}"
    assert re.search(r"from \.\.db import datos_conexion\b", almacen), "solo debe usar los datos de conexión"


def test_los_agentes_con_texto_del_alumno_usan_el_filtro():
    for modulo in ("profesor", "examinador", "analizador"):
        codigo = _python(APP / "ia" / "agentes" / f"{modulo}.py")
        assert re.search(r"privacidad\.filtrar\w*\(", codigo), f"{modulo}.py no filtra el texto del alumno"


def test_cada_agente_tiene_sus_instrucciones_en_markdown():
    """Entregable del reto y fuente única de los prompts."""
    for modulo in (APP / "ia" / "agentes").glob("*.py"):
        if modulo.stem.startswith("_"):
            continue
        assert (config.DIR_AGENTES / f"{modulo.stem}.md").exists(), f"falta agentes/{modulo.stem}.md"


@pytest.fixture
def capturar(monkeypatch):
    """Intercepta TODO lo que se enviaría a la IA."""
    enviado: list[str] = []
    original = cliente.completar

    async def espia(ficha, mensajes, **kw):
        enviado.append(json.dumps(mensajes, ensure_ascii=False))
        return await original(ficha, mensajes, **kw)
    monkeypatch.setattr(cliente, "completar", espia)
    return enviado


def _sin_fugas(enviado: list[str]):
    assert enviado, "no se ha llamado a la IA"
    todo = "\n".join(enviado)
    fugas = [f for f in FUGAS if f in todo]
    assert not fugas, f"Han llegado a la IA datos personales o el ID del alumno: {fugas}"


async def test_profesor_no_envia_datos_personales_ni_id(capturar):
    primera = await profesor.responder(profesor.PeticionProfesor(
        alumno_id=CANARIO_ID, duda=DATOS_PERSONALES + ". ¿Qué es Python?", video_id="v01"))
    # La conversación se reconstruye desde el servidor: lo guardado también está filtrado.
    await profesor.responder(profesor.PeticionProfesor(
        alumno_id=CANARIO_ID, duda="¿Y quién lo creó?", video_id="v01",
        consulta_previa_ids=[primera["consulta_id"]]))
    _sin_fugas(capturar)
    from app.ia import almacen
    assert not [f for f in FUGAS[:-1] if f in json.dumps(almacen.datos_del_alumno(CANARIO_ID), ensure_ascii=False)]


async def test_examinador_no_envia_datos_personales_ni_id(capturar):
    await examinador.corregir(examinador.PeticionExaminador(
        alumno_id=CANARIO_ID, video_id="v01", respuesta=DATOS_PERSONALES + ". Se ejecuta línea a línea."))
    _sin_fugas(capturar)


async def test_analizador_no_envia_datos_personales_ni_id(capturar):
    await analizador.informe([analizador.SemanaAlumno(alumno_id=CANARIO_ID, dudas=[DATOS_PERSONALES])])
    _sin_fugas(capturar)


async def test_la_lectura_del_panel_no_envia_ids_de_alumnos(capturar):
    from app.ia import almacen, analitica
    for i in range(6):
        almacen.registrar_eventos(f"{CANARIO_ID}-{i}", [
            {"tipo": "fragmento_visto", "video_id": "v01", "fragmento_id": "v01-f1", "valor": 0.5},
            {"tipo": "respuesta_fragmento", "video_id": "v01", "fragmento_id": "v01-f1", "valor": 0}])
    r = await analizador.lectura_panel(analitica.para_ia(analitica.calcular()))
    assert r["origen"] == "ia" and capturar
    _sin_fugas(capturar)
    assert CANARIO_ID not in json.dumps(r, ensure_ascii=False)


async def test_selector_no_recibe_nada_del_alumno_salvo_el_formulario(capturar):
    await selector.generar(selector.PeticionItinerario(respuestas={
        "nivel": "otro_lenguaje", "intereses": ["datos"], "objetivo": "empleo",
        "disponibilidad_min": 30, "por_empresa": True}))
    _sin_fugas(capturar)
    contenido = json.loads(capturar[0])[0]["content"]
    assert "Ya programo en otro lenguaje" in contenido       # la IA ve preguntas y respuestas en texto
    assert "dedicarle al día" not in contenido and "empresa" not in contenido  # pero no las solo_codigo (SPEC §6)


async def test_lo_que_se_muestra_como_enviado_no_tiene_identificadores():
    r = await analizador.informe([analizador.SemanaAlumno(alumno_id=CANARIO_ID, dudas=[DATOS_PERSONALES])])
    texto = json.dumps(r["enviado_ia"], ensure_ascii=False)
    assert r["enviado_ia"][0]["alias"] == "A1"
    assert not [f for f in FUGAS if f in texto]


async def test_analizador_filtra_dudas_y_respuestas_completas(capturar):
    a = analizador.SemanaAlumno(
        alumno_id=CANARIO_ID, nivel_inicial="nunca", objetivo="empleo",
        dudas=[analizador.Duda(texto=DATOS_PERSONALES + " ¿qué es una tupla?", concepto="tuplas",
                               respuesta_ia="Hola Lucía Fernández, una tupla es inmutable", video="Las tuplas")])
    await analizador.informe([a])
    _sin_fugas(capturar)


async def test_profesor_ve_lo_visto_pero_no_el_contenido_de_lo_pendiente(capturar):
    """Contexto del curso HASTA ese momento: resúmenes de lo visto; de lo que viene, solo títulos."""
    await profesor.responder(profesor.PeticionProfesor(
        alumno_id="x", duda="¿qué es interpretado?", video_id="v01", fragmento_id="v01-f2"))
    enviado = capturar[0]
    assert "Quién creó Python." in enviado                 # fragmento anterior del mismo vídeo: visto
    assert "Condicionales" in enviado and "Bucles" in enviado  # títulos de lo pendiente
    assert "Conceptos: if" not in enviado and "Conceptos: for" not in enviado  # contenido de lo pendiente: no


async def test_profesor_en_un_video_posterior_recibe_el_resumen_de_los_anteriores(capturar):
    from app.ia import catalogo as cat
    ctx = cat.contexto_hasta("v03", "")
    assert any("Historia de Python" in linea for linea in ctx["visto"])
    assert any("Condicionales" in linea for linea in ctx["visto"])
    assert ctx["pendiente"] == []


def test_docker_y_uv_instalan_las_mismas_versiones():
    """Docker instala backend/requirements.txt y en local se usa backend/pyproject.toml con uv:
    si las versiones se separan, lo que pasa en local puede fallar en Docker."""
    import tomllib
    backend = APP.parent
    if not (backend / "pyproject.toml").exists():
        pytest.skip("en Docker no se copia pyproject.toml")

    def fijadas(lineas):
        return {re.split(r"[\[=@ ]", x, maxsplit=1)[0].lower().replace("_", "-"): x.split("==")[1] if "==" in x else "url"
                for x in (lin.strip() for lin in lineas) if x and not x.startswith("#")}
    docker = fijadas((backend / "requirements.txt").read_text(encoding="utf-8").splitlines())
    uv = fijadas(tomllib.loads((backend / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"])
    uv["es-core-news-md"] = "url"  # en pyproject la URL va en [tool.uv.sources]
    assert docker == uv

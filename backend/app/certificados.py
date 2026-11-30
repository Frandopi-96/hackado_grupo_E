"""Certificados verificables de curso completado, firmados con Ed25519 (JWT EdDSA).

Convive con el certificado visual de docs/CERTIFICADO.md (decisión en BITACORA.md):
este es el que una empresa puede verificar sin confiar en nadie, solo en la clave pública.

- Claves: scripts/generar_claves_certificado.py. La privada se lee de CERT_CLAVE_PRIVADA
  (PEM) o del archivo CERT_CLAVE_PRIVADA_ARCHIVO (por defecto /claves/certificado_privada.pem).
- Criterios para emitir: CRITERIOS, en este archivo y en ningún otro sitio.
- Solo emite el propio alumno con sesión iniciada, y nunca a menores de edad.
- El JWT va firmado, NO cifrado: quien tenga el QR lee el nombre y el curso (es el objetivo).
- Nada de este flujo pasa por la IA.
"""

import html
import io
import os
import secrets
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlencode

import jwt
import psycopg
import qrcode
from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from fpdf import FPDF
from pydantic import BaseModel, ConfigDict, Field

from .auth import alumno_actual
from .db import conectar, get_conn
from .ia import catalogo

router = APIRouter(tags=["certificados"])

ACADEMIA = "480 Academy"

# Criterios de "curso acabado". Único sitio donde se configuran.
CRITERIOS = {
    "todos_los_videos": True,   # todos los vídeos del curso en video_completado (vistos o por test)
    "test_final_aprobado": True,  # solo si el curso tiene "test_final" en el catálogo (hoy no lo tiene)
}

ESQUEMA_CERTIFICADO = """
CREATE TABLE IF NOT EXISTS certificado (
    id          TEXT PRIMARY KEY,
    alumno_id   UUID NOT NULL REFERENCES alumno(id) ON DELETE CASCADE,
    curso_id    TEXT NOT NULL,
    jwt         TEXT NOT NULL,
    emitido_en  TIMESTAMPTZ NOT NULL DEFAULT now(),
    revocado    BOOLEAN NOT NULL DEFAULT false,
    motivo_revocacion TEXT,
    UNIQUE (alumno_id, curso_id)
);
"""

_tabla_lista = False
_cerrojo = threading.Lock()


def asegurar_tabla() -> None:
    global _tabla_lista
    if _tabla_lista:
        return
    with _cerrojo:
        if not _tabla_lista:
            with conectar() as conn:
                conn.execute(ESQUEMA_CERTIFICADO)
            _tabla_lista = True


def base_url() -> str:
    return os.environ.get("BASE_URL", "http://localhost:8080").rstrip("/")


# ---------- Claves ----------

@lru_cache
def clave_privada():
    pem = os.environ.get("CERT_CLAVE_PRIVADA", "").strip()
    if not pem:
        ruta = Path(os.environ.get("CERT_CLAVE_PRIVADA_ARCHIVO", "/claves/certificado_privada.pem"))
        if not ruta.exists():
            raise RuntimeError("Falta la clave privada: ejecuta scripts/generar_claves_certificado.py")
        pem = ruta.read_text()
    return serialization.load_pem_private_key(pem.encode(), password=None)


@lru_cache
def clave_publica_pem() -> str:
    return clave_privada().public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


# ---------- Emisión ----------

class NoCumpleCriterios(Exception):
    pass


def _nuevo_id() -> str:
    # Mismo formato que CERTIFICADO.md: XXXX-XXXX sin O, 0, I ni 1.
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    c = "".join(secrets.choice(alfabeto) for _ in range(8))
    return f"{c[:4]}-{c[4:]}"


def comprobar_criterios(conn: psycopg.Connection, alumno_id, curso_id: str) -> datetime:
    """Lanza NoCumpleCriterios si el curso no está acabado. Devuelve la fecha de finalización."""
    curso = catalogo.curso(curso_id)
    ids = [v["id"] for v in catalogo.videos(curso_id)]
    filas = conn.execute(
        "SELECT video_id, completado_en FROM video_completado WHERE alumno_id = %s AND video_id = ANY(%s)",
        (alumno_id, ids)).fetchall()
    if CRITERIOS["todos_los_videos"] and len(filas) < len(ids):
        raise NoCumpleCriterios(f"Faltan vídeos por completar: {len(filas)} de {len(ids)}")
    if CRITERIOS["test_final_aprobado"] and curso.get("test_final"):
        raise NoCumpleCriterios("Falta aprobar el test final del curso")  # aún no existe en el prototipo
    return max((f["completado_en"] for f in filas), default=datetime.now(timezone.utc))


def emitir_certificado(conn: psycopg.Connection, alumno: dict, curso_id: str) -> dict:
    """Emite (o devuelve el ya emitido) el certificado del alumno para el curso."""
    asegurar_tabla()
    if alumno["es_menor"]:
        raise NoCumpleCriterios("Los certificados verificables no se emiten a menores de edad")
    existente = conn.execute(
        "SELECT * FROM certificado WHERE alumno_id = %s AND curso_id = %s",
        (alumno["id"], curso_id)).fetchone()
    if existente:
        return existente
    fin = comprobar_criterios(conn, alumno["id"], curso_id)
    persona = conn.execute("SELECT nombre, apellidos FROM alumno WHERE id = %s", (alumno["id"],)).fetchone()
    curso = catalogo.curso(curso_id)
    ahora = datetime.now(timezone.utc)
    cid = _nuevo_id()
    payload = {
        "iss": ACADEMIA,
        "jti": cid,
        "nombre": f"{persona['nombre']} {persona['apellidos']}",
        "curso": curso["titulo"],
        "curso_id": curso_id,
        "horas": round(sum(v.get("duracion_s", 0) for v in catalogo.videos(curso_id)) / 3600, 1),
        "nota": None,  # el prototipo no tiene nota de curso: se muestra "Apto"
        "fecha_finalizacion": fin.date().isoformat(),
        "fecha_emision": ahora.date().isoformat(),
        "iat": int(ahora.timestamp()),
    }
    token = jwt.encode(payload, clave_privada(), algorithm="EdDSA")
    return conn.execute(
        """INSERT INTO certificado (id, alumno_id, curso_id, jwt, emitido_en)
           VALUES (%s, %s, %s, %s, %s) RETURNING *""",
        (cid, alumno["id"], curso_id, token, ahora)).fetchone()


def revocar(conn: psycopg.Connection, cert_id: str, motivo: str) -> bool:
    asegurar_tabla()
    r = conn.execute("UPDATE certificado SET revocado = true, motivo_revocacion = %s WHERE id = %s",
                     (motivo, cert_id))
    return r.rowcount == 1


# ---------- Verificación ----------

def verificar(conn: psycopg.Connection, token: str) -> dict:
    asegurar_tabla()
    try:
        datos = jwt.decode(token, clave_privada().public_key(), algorithms=["EdDSA"],
                           options={"require": ["jti", "iat"]})
    except jwt.InvalidTokenError:
        return {"valido": False, "motivo": "Firma no válida: el certificado es falso o ha sido manipulado",
                "datos": {}}
    fila = conn.execute("SELECT revocado, motivo_revocacion FROM certificado WHERE id = %s",
                        (datos["jti"],)).fetchone()
    if fila is None:
        return {"valido": False, "motivo": "Certificado no registrado por la academia", "datos": datos}
    if fila["revocado"]:
        return {"valido": False, "motivo": f"Certificado revocado: {fila['motivo_revocacion'] or 'sin motivo'}",
                "datos": datos}
    return {"valido": True, "motivo": "Firma correcta y certificado vigente", "datos": datos}


# ---------- URLs ----------

def urls(cert_id: str, token: str) -> dict:
    b = base_url()
    return {
        "url_verificacion": f"{b}/verificar?t={token}",
        "url_corta": f"{b}/verificar/{cert_id}",
        "url_pdf": f"{b}/api/certificados/{cert_id}/pdf",
    }


def url_linkedin(cert_id: str, curso: str, fecha_emision: datetime) -> str:
    params = {
        "startTask": "CERTIFICATION_NAME",
        "name": curso,
        "organizationName": ACADEMIA,
        "issueYear": fecha_emision.year,
        "issueMonth": fecha_emision.month,
        "certUrl": f"{base_url()}/verificar/{cert_id}",
        "certId": cert_id,
    }
    return "https://www.linkedin.com/profile/add?" + urlencode(params, quote_via=quote)


def _salida(fila: dict) -> dict:
    curso = catalogo.curso(fila["curso_id"])["titulo"]
    return {"id": fila["id"], "curso_id": fila["curso_id"], "curso": curso,
            "emitido_en": fila["emitido_en"].isoformat(), "revocado": fila["revocado"],
            "jwt": fila["jwt"], **urls(fila["id"], fila["jwt"]),
            "url_linkedin": url_linkedin(fila["id"], curso, fila["emitido_en"])}


# ---------- PDF ----------

def _latin1(texto) -> str:
    return str(texto).encode("latin-1", "replace").decode("latin-1")


def generar_pdf(datos: dict, url_qr: str) -> bytes:
    pdf = FPDF(orientation="L", format="A4")
    pdf.set_auto_page_break(False)
    pdf.add_page()
    pdf.set_fill_color(31, 34, 34)
    pdf.rect(0, 0, 297, 210, "F")
    pdf.set_draw_color(57, 254, 144)
    pdf.set_line_width(1.2)
    pdf.rect(10, 10, 277, 190)

    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(20, 22)
    pdf.cell(0, 10, _latin1(ACADEMIA))
    pdf.set_text_color(28, 249, 252)
    pdf.set_font("Helvetica", "", 12)
    pdf.set_xy(20, 36)
    pdf.cell(0, 8, _latin1("CERTIFICADO DE FINALIZACIÓN"))

    pdf.set_text_color(208, 213, 210)
    pdf.set_font("Helvetica", "", 13)
    pdf.set_xy(20, 62)
    pdf.cell(0, 8, _latin1("Se certifica que"))
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 28)
    pdf.set_xy(20, 72)
    pdf.cell(180, 14, _latin1(datos["nombre"]))
    pdf.set_text_color(208, 213, 210)
    pdf.set_font("Helvetica", "", 13)
    pdf.set_xy(20, 92)
    pdf.cell(0, 8, _latin1("ha completado el curso"))
    pdf.set_text_color(57, 254, 144)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_xy(20, 102)
    pdf.cell(180, 12, _latin1(datos["curso"]))

    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "", 12)
    nota = "Apto" if datos.get("nota") is None else datos["nota"]
    filas = [("Horas", f"{datos['horas']} h"), ("Nota", nota),
             ("Finalizado", datos["fecha_finalizacion"]), ("Emitido", datos["fecha_emision"]),
             ("Código", datos["jti"])]
    y = 128
    for etiqueta, valor in filas:
        pdf.set_xy(20, y)
        pdf.set_text_color(208, 213, 210)
        pdf.cell(35, 8, _latin1(etiqueta))
        pdf.set_text_color(255, 255, 255)
        pdf.cell(100, 8, _latin1(valor))
        y += 9

    img = qrcode.make(url_qr, border=2).get_image()
    pdf.image(img, x=205, y=60, w=70, h=70)
    pdf.set_text_color(208, 213, 210)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(195, 134)
    pdf.multi_cell(90, 5, _latin1("Escanea el código para verificar la firma digital (Ed25519) "
                                  "de este certificado."), align="C")
    return bytes(pdf.output())


# ---------- Página de verificación ----------

def _pagina(resultado: dict) -> str:
    e = html.escape
    d = resultado["datos"]
    if resultado["valido"]:
        color, icono, titulo = "#1f9d55", "✔", "Certificado válido"
        nota = "Apto" if d.get("nota") is None else d["nota"]
        filas = [("Alumno", d["nombre"]), ("Curso", d["curso"]), ("Horas", f"{d['horas']} h"),
                 ("Nota", nota), ("Finalizado", d["fecha_finalizacion"]),
                 ("Emitido", d["fecha_emision"]), ("Código", d["jti"]), ("Emisor", d.get("iss", ""))]
        tabla = "".join(f"<tr><th>{e(str(k))}</th><td>{e(str(v))}</td></tr>" for k, v in filas)
    else:
        color, icono, titulo = "#d64545", "✖", "Certificado no válido o manipulado"
        tabla = ""
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{e(titulo)} · {ACADEMIA}</title>
<style>
body{{margin:0;font-family:system-ui,-apple-system,sans-serif;background:#1F2222;color:#fff}}
main{{max-width:480px;margin:0 auto;padding:24px 16px}}
.marca{{font-weight:700;letter-spacing:1px}} .marca span{{color:#39FE90}}
.estado{{background:{color};border-radius:16px;padding:24px;text-align:center;margin:20px 0}}
.estado .i{{font-size:56px;line-height:1}} .estado h1{{font-size:24px;margin:12px 0 4px}}
.estado p{{margin:0;opacity:.9}}
table{{width:100%;border-collapse:collapse;background:#2a2e2e;border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:12px;border-bottom:1px solid #3a3f3f;font-size:16px}}
th{{color:#D0D5D2;font-weight:500;width:38%}}
small{{display:block;margin-top:20px;color:#D0D5D2;opacity:.7}}
</style></head><body><main>
<div class="marca">480 <span>ACADEMY</span></div>
<div class="estado"><div class="i">{icono}</div><h1>{e(titulo)}</h1><p>{e(resultado["motivo"])}</p></div>
{f"<table>{tabla}</table>" if tabla else ""}
<small>Verificación con la firma digital Ed25519 de {ACADEMIA}.
Clave pública: /.well-known/certificados-pubkey</small>
</main></body></html>"""


# ---------- Endpoints ----------

class EmitirIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # que no se cuele un alumno_id
    curso_id: str | None = Field(default=None, max_length=60)


@router.get("/.well-known/certificados-pubkey", response_class=PlainTextResponse)
def clave_publica():
    """Clave pública Ed25519 (PEM) para que cualquiera verifique los JWT sin preguntarnos."""
    return clave_publica_pem()


@router.post("/api/certificados/emitir", status_code=status.HTTP_201_CREATED)
def emitir(datos: EmitirIn, alumno: dict = Depends(alumno_actual),
           conn: psycopg.Connection = Depends(get_conn)) -> dict:
    try:
        curso_id = datos.curso_id or catalogo.curso()["id"]
        catalogo.curso(curso_id)
    except catalogo.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso no encontrado")
    try:
        return _salida(emitir_certificado(conn, alumno, curso_id))
    except NoCumpleCriterios as ex:
        raise HTTPException(status.HTTP_409_CONFLICT, str(ex))


@router.get("/api/certificados")
def mis_certificados(alumno: dict = Depends(alumno_actual),
                     conn: psycopg.Connection = Depends(get_conn)) -> list[dict]:
    asegurar_tabla()
    filas = conn.execute("SELECT * FROM certificado WHERE alumno_id = %s ORDER BY emitido_en",
                         (alumno["id"],)).fetchall()
    return [_salida(f) for f in filas]


@router.get("/api/certificados/{cert_id}/pdf")
def descargar_pdf(cert_id: str, alumno: dict = Depends(alumno_actual),
                  conn: psycopg.Connection = Depends(get_conn)):
    asegurar_tabla()
    fila = conn.execute("SELECT * FROM certificado WHERE id = %s AND alumno_id = %s",
                        (cert_id, alumno["id"])).fetchone()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Certificado no encontrado")
    datos = jwt.decode(fila["jwt"], clave_privada().public_key(), algorithms=["EdDSA"])
    pdf = generar_pdf(datos, urls(fila["id"], fila["jwt"])["url_verificacion"])
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="certificado-{cert_id}.pdf"'})


@router.get("/api/verificar")
def verificar_json(t: str = Query(min_length=1, max_length=4000),
                   conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Para integraciones de empresas: {"valido", "motivo", "datos"}."""
    return verificar(conn, t)


@router.get("/verificar", response_class=HTMLResponse)
def verificar_pagina(t: str = Query(default="", max_length=4000),
                     conn: psycopg.Connection = Depends(get_conn)):
    r = verificar(conn, t)
    return HTMLResponse(_pagina(r), status_code=200 if r["valido"] else 400)


@router.get("/verificar/{cert_id}", response_class=HTMLResponse)
def verificar_corta(cert_id: str, conn: psycopg.Connection = Depends(get_conn)):
    asegurar_tabla()
    fila = conn.execute("SELECT jwt FROM certificado WHERE id = %s", (cert_id[:20],)).fetchone()
    if fila is None:
        r = {"valido": False, "motivo": "No encontramos este certificado", "datos": {}}
        return HTMLResponse(_pagina(r), status_code=404)
    r = verificar(conn, fila["jwt"])
    return HTMLResponse(_pagina(r), status_code=200 if r["valido"] else 400)

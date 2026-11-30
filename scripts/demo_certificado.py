"""Demo de certificados verificables: crea un alumno de ejemplo con el curso completado,
emite su certificado e imprime las URL para enseñar la verificación.

    docker compose exec backend python /ia/scripts/demo_certificado.py
    docker compose exec backend python /ia/scripts/demo_certificado.py --revocar XXXX-XXXX

Cada ejecución borra y vuelve a crear el alumno de demo (y su certificado).
"""

import argparse
import sys
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "backend") if (RAIZ / "backend").exists() else "/app")

from argon2 import PasswordHasher  # noqa: E402

from app import certificados, evaluacion  # noqa: E402
from app.db import conectar, crear_tablas  # noqa: E402
from app.ia import catalogo  # noqa: E402

EMAIL = "demo-certificado@480academy.example"
PASSWORD = "demo-certificado-480"


def manipular(token: str) -> str:
    """Cambia un carácter en mitad del payload, dejando la firma original."""
    cab, carga, firma = token.split(".")
    i = len(carga) // 2
    nuevo = "B" if carga[i] != "B" else "C"
    return ".".join([cab, carga[:i] + nuevo + carga[i + 1:], firma])


def crear_demo() -> None:
    crear_tablas()
    certificados.asegurar_tabla()
    evaluacion.asegurar_tablas()
    curso = catalogo.curso()
    with conectar() as conn:
        conn.execute("DELETE FROM alumno WHERE email = %s", (EMAIL,))
        alumno_id = uuid.uuid4()
        conn.execute(
            """INSERT INTO alumno (id, nombre, apellidos, email, password_hash, es_menor)
               VALUES (%s, 'Lucía', 'Martín Demo', %s, %s, false)""",
            (alumno_id, EMAIL, PasswordHasher().hash(PASSWORD)))
        for v in catalogo.videos(curso["id"]):
            conn.execute("INSERT INTO video_completado (alumno_id, video_id, via) VALUES (%s, %s, 'video')",
                         (alumno_id, v["id"]))
        # Curso completado: retos de cada módulo y test final aprobados (HU9, HU10)
        for m in curso["modulos"]:
            conn.execute("INSERT INTO reto_modulo (alumno_id, curso_id, modulo_id, nota) VALUES (%s, %s, %s, 10)",
                         (alumno_id, curso["id"], m["id"]))
        conn.execute("""INSERT INTO test_final (alumno_id, curso_id, preguntas, aciertos, aprobado, corregido_en)
                        VALUES (%s, %s, '[]', 12, true, now())""", (alumno_id, curso["id"]))
        cert = certificados.emitir_certificado(conn, {"id": alumno_id, "es_menor": False}, curso["id"])

    u = certificados.urls(cert["id"], cert["jwt"])
    linkedin = certificados.url_linkedin(cert["id"], curso["titulo"], cert["emitido_en"])
    print(f"\nCertificado emitido: {cert['id']} · {curso['titulo']} · Lucía Martín Demo\n")
    print("✔ URL válida:\n  " + u["url_verificacion"] + "\n")
    print("✖ URL manipulada (un carácter cambiado en el payload):\n  "
          + u["url_verificacion"].replace(cert["jwt"], manipular(cert["jwt"])) + "\n")
    print("URL corta:\n  " + u["url_corta"] + "\n")
    print("Añadir a LinkedIn:\n  " + linkedin + "\n")
    print("JSON para empresas:\n  " + u["url_verificacion"].replace("/verificar?", "/api/verificar?") + "\n")
    base = certificados.base_url()
    print(f"Pantalla del alumno (PDF y LinkedIn): {base}/login.html → {base}/certificados.html")
    print(f"  email: {EMAIL}   contraseña: {PASSWORD}\n")
    print(f"Para revocarlo: docker compose exec backend python /ia/scripts/demo_certificado.py --revocar {cert['id']}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--revocar", metavar="ID", help="revoca el certificado con ese id")
    p.add_argument("--motivo", default="Revocado por la academia")
    args = p.parse_args()
    if args.revocar:
        with conectar() as conn:
            ok = certificados.revocar(conn, args.revocar, args.motivo)
        print(f"Certificado {args.revocar} revocado." if ok else f"No existe el certificado {args.revocar}.")
    else:
        crear_demo()


if __name__ == "__main__":
    main()

"""Genera, una sola vez, el par de claves Ed25519 con el que se firman los certificados.

Uso (desde la raíz del repo):  python scripts/generar_claves_certificado.py
Crea claves/certificado_privada.pem y claves/certificado_publica.pem. La carpeta claves/
está en .gitignore y docker-compose la monta en el backend en solo lectura.
Si ya existen, no las toca: cambiarlas invalidaría todos los certificados emitidos.
"""

from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

CARPETA = Path(__file__).resolve().parent.parent / "claves"
PRIVADA = CARPETA / "certificado_privada.pem"
PUBLICA = CARPETA / "certificado_publica.pem"

if PRIVADA.exists():
    print(f"Ya existe {PRIVADA}: no se sobrescribe.")
else:
    CARPETA.mkdir(exist_ok=True)
    clave = Ed25519PrivateKey.generate()
    PRIVADA.write_bytes(clave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    PUBLICA.write_bytes(clave.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    print(f"Claves creadas en {CARPETA} (no las subas al repositorio).")

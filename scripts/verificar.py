"""Verificación de la capa de IA (app/ia, tests/ia, scripts). Sensores deterministas del harness.
El código de otras partes (auth, perfil, frontend...) lo revisa su responsable.

    uv run --project backend python scripts/verificar.py --rapido   # tras cada edición: linter + secretos
    uv run --project backend python scripts/verificar.py            # al terminar: + todos los tests

La lógica vive aquí, en el proyecto: la usan las personas, los hooks del editor y, en el
futuro, la integración continua.

--hook: formato para hooks del editor. Si algo falla, escribe el error en stderr
y sale con código 2, que es lo que hace que el error VUELVA al agente para que lo corrija.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BACKEND = RAIZ / "backend"

# Patrones de secretos. Solo se buscan en ficheros que irían a Git (no ignorados).
SECRETOS = [
    ("clave de Scaleway", re.compile(r"SCW_SECRET_KEY\s*=\s*['\"]?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")),
    ("API key asignada", re.compile(r"(?:MISTRAL|OPENAI|ANTHROPIC|HF|SCW)_(?:API_|SECRET_)?(?:KEY|TOKEN)\s*=\s*['\"]?[A-Za-z0-9_\-]{16,}")),
    ("clave tipo sk-", re.compile(r"\bsk-[A-Za-z0-9]{20,}")),
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
EXCLUIR_SECRETOS = {"scripts/verificar.py"}  # este fichero contiene los patrones


def ficheros_versionables() -> list[Path]:
    """Ficheros que están o podrían estar en Git (respeta .gitignore)."""
    salida = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=RAIZ,
                            capture_output=True, text=True, check=True).stdout
    return [RAIZ / f for f in salida.splitlines() if f and f not in EXCLUIR_SECRETOS]


def buscar_secretos() -> list[str]:
    hallazgos = []
    for ruta in ficheros_versionables():
        if not ruta.is_file() or ruta.stat().st_size > 2_000_000:
            continue
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for nombre, patron in SECRETOS:
            for m in patron.finditer(texto):
                linea = texto.count("\n", 0, m.start()) + 1
                hallazgos.append(f"{ruta.relative_to(RAIZ)}:{linea}: posible {nombre} (no subas secretos; usa backend/.env)")
    return hallazgos


def ejecutar(nombre: str, comando: list[str]) -> str | None:
    r = subprocess.run(comando, cwd=BACKEND, capture_output=True, text=True)
    if r.returncode == 0:
        return None
    return f"── {nombre} ha fallado ──\n{(r.stdout + r.stderr).strip()[-3000:]}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true", help="solo linter y secretos (para después de cada edición)")
    ap.add_argument("--hook", action="store_true", help="salida para hooks del editor (exit 2 si falla)")
    args = ap.parse_args()

    errores = []
    if secretos := buscar_secretos():
        errores.append("── Secretos detectados ──\n" + "\n".join(secretos))
    if e := ejecutar("linter (ruff)", ["uv", "run", "ruff", "check", "--config", "pyproject.toml", "app/ia", "../tests/ia", "../scripts"]):
        errores.append(e)
    if not args.rapido and (e := ejecutar("tests (pytest)", ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider"])):
        errores.append(e)

    if errores:
        print("\n\n".join(errores), file=sys.stderr if args.hook else sys.stdout)
        return 2 if args.hook else 1
    if not args.hook:
        print("✔ verificación " + ("rápida" if args.rapido else "completa") + " superada")
    return 0


if __name__ == "__main__":
    sys.exit(main())

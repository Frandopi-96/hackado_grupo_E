"""Informe semanal del Analizador: fichas de los alumnos para los tutores y qué fragmentos
del curso cuestan más (con FAQ en borrador para el creador).

Antes borra lo que ha superado el plazo de retención (almacen.purgar). Escribe
datos/revision/informe-<fecha>.md (o en pantalla dentro de Docker). Lee la memoria de la
aplicación, así que se ejecuta dentro de Docker:

    docker compose exec backend python /ia/scripts/informe_semanal.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# En local el código está en backend/; dentro de Docker, en /app.
sys.path.insert(0, str(RAIZ / "backend") if (RAIZ / "backend").exists() else "/app")

from app.ia import almacen, catalogo, config  # noqa: E402
from app.ia.agentes import analizador  # noqa: E402


async def main() -> None:
    print(f"Modo IA: {config.modo()}")
    print(f"Retención: borrados {almacen.purgar()}")
    curso = catalogo.curso()
    alumnos = [analizador.construir_semana(a) for a in almacen.alumnos_conocidos()]
    r = await analizador.informe(alumnos, curso_id=curso["id"])
    lineas = [f"# Informe semanal · {r['semana']}", "", r["resumen_grupo"], ""]
    lineas += [f"- **[{f['alerta']}]** {f['resumen'] or ', '.join(f['motivos'])}" for f in r["fichas"]]
    texto = "\n".join(lineas) + "\n\n" + analizador.contenido_markdown(r["contenido"], curso["titulo"])
    destino = guardar(f"informe-{date.today():%Y-%m-%d}.md", texto)
    print(f"{len(r['fichas'])} fichas → {destino} · {r['metricas'].get('coste_eur', 0):.4f} €")


def guardar(nombre: str, texto: str) -> str:
    """En datos/revision/. Dentro de Docker datos/ es de solo lectura: se escribe en pantalla."""
    ruta = RAIZ / "datos" / "revision" / nombre
    try:
        ruta.parent.mkdir(exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
        return f"datos/revision/{nombre}"
    except OSError:
        print(texto)
        return "pantalla (datos/ es de solo lectura dentro de Docker)"


def ejecutar(principal) -> None:
    try:
        asyncio.run(principal())
    except Exception as e:  # sin PostgreSQL accesible (fuera de Docker) no hay a dónde escribir
        if type(e).__name__ != "OperationalError":
            raise
        sys.exit(f"No hay conexión con PostgreSQL ({e}).\nEjecútalo dentro de Docker: "
                 f"docker compose exec backend python /ia/scripts/{Path(__file__).name}")


if __name__ == "__main__":
    ejecutar(main)

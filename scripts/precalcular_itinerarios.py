"""Precalcula el itinerario de TODOS los perfiles posibles del formulario (HU2).

El formulario tiene solo opciones cerradas: 3 niveles × 15 combinaciones de intereses ×
3 objetivos = 135 perfiles. Calcularlos una vez por versión del curso (o del prompt del
Selector) deja la caché llena: en producción el alumno recibe su plan al instante, sin IA y
sin coste. La llamada en vivo queda solo de respaldo. Escribe una muestra para que el equipo
la revise (datos/revision/itinerarios.md, o en pantalla dentro de Docker).

Tiene que llenar la caché de la aplicación, así que se ejecuta dentro de Docker:

    docker compose exec -e IA_MODO=simulado backend python /ia/scripts/precalcular_itinerarios.py  # gratis
    docker compose exec backend python /ia/scripts/precalcular_itinerarios.py --tope-eur 0.20

Coste estimado con DeepSeek V4 Flash: ~0,0011 € por perfil (≈ 0,15 € los 135). Los perfiles
ya en caché no se vuelven a pagar.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# En local el código está en backend/; dentro de Docker, en /app.
sys.path.insert(0, str(RAIZ / "backend") if (RAIZ / "backend").exists() else "/app")

from app.ia import catalogo, config, formulario  # noqa: E402
from app.ia.agentes import selector  # noqa: E402


def perfiles() -> list[dict]:
    """Todas las combinaciones de lo que ve la IA; lo solo_codigo, con su primera opción."""
    ejes = []
    for p in formulario.definicion()["preguntas"]:
        ids = [o["id"] for o in p["opciones"]]
        if p.get("solo_codigo"):
            ejes.append([(p["id"], ids[0])])
        elif p["tipo"] == "multiple":
            ejes.append([(p["id"], list(c)) for n in range(1, (p.get("max") or len(ids)) + 1)
                         for c in itertools.combinations(ids, n)])
        else:
            ejes.append([(p["id"], i) for i in ids])
    return [dict(combinacion) for combinacion in itertools.product(*ejes)]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--curso")
    ap.add_argument("--tope-eur", type=float, default=0.20)
    args = ap.parse_args()
    curso = catalogo.curso(args.curso)
    todos = perfiles()
    print(f"Modo IA: {config.modo()} · {len(todos)} perfiles · curso {curso['id']}")
    gastado, origenes, lineas = 0.0, {}, ["# Itinerarios precalculados", "",
                                          "Muestra para revisión humana (un perfil de cada nivel y objetivo).", ""]
    vistos = set()
    for r in todos:
        if gastado >= args.tope_eur:
            print(f"Tope de {args.tope_eur} € alcanzado: paro.")
            break
        plan, m = await selector.generar(selector.PeticionItinerario(curso_id=curso["id"], respuestas=r))
        gastado += 0 if m.get("simulado") else m.get("coste_eur", 0)
        origenes[plan["origen"]] = origenes.get(plan["origen"], 0) + 1
        if (r["nivel"], r["objetivo"]) not in vistos:
            vistos.add((r["nivel"], r["objetivo"]))
            opcionales = [v["titulo"] for mod in plan["modulos"] for v in mod["videos"] if v["estado"] == "opcional"]
            lineas += [f"## {r['nivel']} · {r['objetivo']} · {', '.join(r['intereses'])}", "", plan["mensaje"], "",
                       f"Opcionales: {', '.join(opcionales) or 'ninguno'}", ""]
    destino = guardar("itinerarios.md", "\n".join(lineas))
    print(f"Hecho: {origenes} · gasto real {gastado:.4f} € → {destino}")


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

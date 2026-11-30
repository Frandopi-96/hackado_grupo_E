"""Reparte en los últimos días la actividad de los alumnos de ejemplo de la demo.

scripts/preparar_demo.py crea a los alumnos de ejemplo en el momento, así que toda su actividad
cae hoy. Para que el panel del tutor se vea como un grupo real, este script mueve sus eventos,
dudas, retos y vídeos completados a días anteriores (dentro de la última semana).
Solo toca las cuentas @ejemplo.com: nunca la del presentador.

    docker compose exec backend python /ia/scripts/historia_demo.py
"""

import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "backend") if (RAIZ / "backend").exists() else "/app")

from app.db import conectar  # noqa: E402
from app.ia import almacen  # noqa: E402

# Días hacia atrás en los que estudió cada alumno de ejemplo (0 = hoy).
DIAS = {"lucia@ejemplo.com": [0, 1, 2, 3, 4, 6], "sara@ejemplo.com": [1, 3, 5],
        "marcos@ejemplo.com": [2, 5], "pablo@ejemplo.com": [0, 4]}


def main():
    random.seed(480)
    with conectar() as conn:
        for email, dias in DIAS.items():
            fila = conn.execute("SELECT id FROM alumno WHERE email = %s", (email,)).fetchone()
            if not fila:
                print(f"No existe {email}: ejecuta antes scripts/preparar_demo.py")
                continue
            alumno_id = str(fila["id"])
            for tabla in ("ia_evento", "ia_consulta", "ia_intento"):
                for r in almacen._sql(f"SELECT id FROM {tabla} WHERE alumno_id = ?", (alumno_id,)):
                    atras = random.choice(dias) * 86400 + random.randint(0, 5 * 3600)
                    almacen._sql(f"UPDATE {tabla} SET momento = momento - ? WHERE id = ?", (atras, r["id"]))
            conn.execute("""UPDATE video_completado SET completado_en = completado_en - make_interval(days => %s)
                            WHERE alumno_id = %s""", (max(dias), fila["id"]))
            print(f"{email}: actividad repartida en {len(dias)} días")


if __name__ == "__main__":
    main()

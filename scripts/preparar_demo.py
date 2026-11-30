"""Prepara una base de datos de demo a través de la API (sin tocar la base de datos a mano).

Crea la cuenta de la demo y cuatro alumnos de ejemplo con progresos distintos, para que la
montaña, el itinerario y el panel del tutor tengan algo que enseñar. Pensado para el modo
simulado (IA_MODO=simulado): no gasta nada. Con la IA real, cada duda y cada reto cuestan
alrededor de 0,001 €.

    docker compose down -v && docker compose up -d --build
    python3 scripts/preparar_demo.py            # http://localhost:8080 por defecto
    docker compose exec backend python /ia/scripts/historia_demo.py   # reparte su actividad en la semana

Cuentas (contraseña de todas: demo-480-academy):
    demo@480academy.es   la del presentador: módulo 1 hecho, va por el 2
    lucia@ejemplo.com    va bien: módulo 3, aciertos altos
    sara@ejemplo.com     suspende los mini retos
    marcos@ejemplo.com   se salta fragmentos, falla y escribe que quiere dejarlo (alerta)
    pablo@ejemplo.com    recién empezado
"""

import http.cookiejar
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

# Reto de cada módulo: el del último vídeo con reto (backend/app/evaluacion.py). La solución de
# referencia se lee del catálogo del repositorio: la API pública no la envía.
_CATALOGO = json.loads((Path(__file__).resolve().parents[1] / "datos" / "catalogo.json").read_text(encoding="utf-8"))
RETO_DE_MODULO = {m["id"]: [v for v in m["videos"] if v.get("mini_reto")][-1] for m in _CATALOGO["modulos"]}

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/") + "/api"
CLAVE = "demo-480-academy"


class Alumno:
    def __init__(self, email: str, nombre: str):
        self.email, self.nombre = email, nombre
        self.web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def llamar(self, metodo: str, ruta: str, datos=None, ok=(200, 201, 204)):
        cuerpo = json.dumps(datos).encode() if datos is not None else None
        peticion = urllib.request.Request(BASE + ruta, data=cuerpo, method=metodo,
                                          headers={"Content-Type": "application/json"} if cuerpo else {})
        try:
            with self.web.open(peticion, timeout=60) as r:
                texto = r.read().decode()
                return json.loads(texto) if texto else None
        except urllib.error.HTTPError as e:
            if e.code in ok:
                return None
            raise SystemExit(f"{metodo} {ruta} -> {e.code}: {e.read().decode()[:200]}") from None

    def alta(self, nivel: str):
        self.llamar("POST", "/auth/registro", {"nombre": self.nombre, "apellidos": "Ejemplo", "email": self.email,
                                               "password": CLAVE, "es_menor": False}, ok=(409,))
        self.llamar("POST", "/auth/login", {"email": self.email, "password": CLAVE})
        self.llamar("POST", "/perfil", {"nivel": nivel, "intereses": ["datos"], "objetivo": "empleo",
                                        "disponibilidad_min": 30, "por_empresa": False})
        self.llamar("POST", "/cursos/python-intro/inscripciones")
        self.llamar("GET", "/cursos/python-intro/itinerario")
        self.llamar("POST", "/ia/itinerario", {})
        return self

    def ver(self, *videos, aciertos=1.0, visto=0.95):
        """Ve los vídeos respondiendo las preguntas de sus fragmentos con la tasa de acierto dada.
        `visto` es la parte de cada sección que ve de verdad; por debajo de 0,75 se la salta adelantando."""
        catalogo = self.llamar("GET", "/catalogo")
        frags = {v["id"]: v["fragmentos"] for m in catalogo["modulos"] for v in m["videos"]}
        for v in videos:
            eventos = []
            for i, f in enumerate(frags[v]):
                eventos.append({"tipo": "fragmento_visto", "video_id": v, "fragmento_id": f["id"], "valor": visto})
                if visto < 0.75:
                    eventos.append({"tipo": "salto_video", "video_id": v, "fragmento_id": f["id"], "valor": round(1 - visto, 2)})
                eventos.append({"tipo": "respuesta_fragmento", "video_id": v, "fragmento_id": f["id"],
                                "valor": 1 if (i + 1) / len(frags[v]) <= aciertos else 0})
            self.llamar("POST", "/ia/eventos", {"eventos": eventos})
            self.llamar("POST", f"/videos/{v}/visto")

    def evento(self, tipo, video, fragmento=None, valor=1, veces=1):
        self.llamar("POST", "/ia/eventos", {"eventos": [{"tipo": tipo, "video_id": video, "fragmento_id": fragmento,
                                                         "valor": valor}] * veces})

    def duda(self, video, texto, segundo=60):
        return self.llamar("POST", "/ia/profesor", {"duda": texto, "video_id": video, "segundo": segundo})

    def reto(self, modulo: int, respuesta: str | None = None):
        """Reto obligatorio del módulo (lo corrige el Examinador). Sin respuesta, la de referencia."""
        video = RETO_DE_MODULO[modulo]
        self.llamar("GET", f"/ia/reto/{video['id']}")
        return self.llamar("POST", f"/cursos/python-intro/modulos/{modulo}/reto",
                           {"respuesta": respuesta or video["mini_reto"]["solucion_referencia"]})


def main():
    print(f"Preparando la demo en {BASE}…")
    demo = Alumno("demo@480academy.es", "Demo").alta("otro_lenguaje")
    demo.ver("v01", "v02", "v03")
    demo.reto(1)

    lucia = Alumno("lucia@ejemplo.com", "Lucía").alta("algo")
    lucia.ver("v01", "v02", "v03", "v04", "v05", "v06", aciertos=0.9, visto=0.98)
    lucia.duda("v05", "¿Cuándo uso elif en vez de otro if?")
    lucia.reto(1)
    lucia.reto(2)

    sara = Alumno("sara@ejemplo.com", "Sara").alta("nunca")
    sara.ver("v01", "v02", aciertos=0.5, visto=0.6)
    sara.reto(1, "print(hola)")
    sara.reto(1, "x = 5")
    sara.duda("v02", "No entiendo por qué me da error el print")

    marcos = Alumno("marcos@ejemplo.com", "Marcos").alta("nunca")
    marcos.ver("v01", aciertos=0.3, visto=0.2)
    marcos.evento("salto_video", "v02", "v02-f1")
    marcos.evento("salto_video", "v02", "v02-f2")
    marcos.duda("v02", "No me entero de nada, estoy agobiado y creo que voy a dejar el curso")

    pablo = Alumno("pablo@ejemplo.com", "Pablo").alta("algo")
    pablo.ver("v01", visto=1.0)

    # Un fragmento que cuesta a casi todos, para el análisis de contenido.
    for alumno in (lucia, sara, marcos, pablo, demo):
        alumno.evento("respuesta_fragmento", "v04", "v04-f2", valor=0)
    lucia.evento("respuesta_fragmento", "v04", "v04-f2", valor=1)

    print("Listo. Entra con demo@480academy.es / demo-480-academy. Panel del tutor: /tutor.html")


if __name__ == "__main__":
    main()

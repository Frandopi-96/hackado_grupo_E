# 480 Academy · Equipo E

Prototipo de academia de vídeos con IA para el Hackadō de Cuatroochenta. Convierte un curso en vídeo (*Introducción a Python*, 12 vídeos) en un recorrido personalizado, interactivo y pensado para el móvil, con un itinerario adaptado a cada alumno, preguntas entre fragmentos, un profesor IA y una montaña que hay que subir.

## Funcionalidades

- **Registro y perfil (HU1):** cuenta con sesión segura y un formulario inicial (nivel, intereses, objetivo y tiempo disponible).
- **Itinerario personalizado (HU2):** el agente Selector marca cada módulo como recomendado u opcional según el perfil y reparte los vídeos en sesiones.
- **Lección por secciones (HU3):** reproductor propio que pausa el vídeo en cada fragmento para hacer una pregunta.
- **Test previo para saltar un vídeo (HU4):** resumen del vídeo y un test corregido en el servidor, sin IA.
- **Profesor IA (HU5):** resuelve dudas sobre el fragmento que se está viendo, con un cupo mensual por alumno.
- **Montaña y personaje (HU6):** el progreso es una montaña con paradas, objetos desbloqueables para el montañista e insignia en la cima.
- **Repaso / Modo 4G (HU7):** tarjetas de repaso escritas por el creador del curso.
- **Panel del tutor (HU8):** analítica del grupo, alertas e informe del agente Analizador, que trabaja con alias y nunca con nombres.
- **Evaluación (HU9 y HU10):** un mini reto por módulo que corrige el agente Examinador y un test final del curso que se corrige con código.
- **Actividad:** racha diaria y puntos (XP) calculados a partir de lo que hace el alumno.
- **Certificados verificables:** al aprobar el test final, PDF firmado digitalmente con un QR que cualquier empresa puede comprobar, y botón para añadirlo a LinkedIn ([detalle](docs/CERTIFICADOS_VERIFICABLES.md)).
- **Privacidad:** un filtro local (spaCy) quita los datos personales antes de cualquier llamada a la IA, y el alumno puede borrar su cuenta y todos sus datos.

## Stack

PWA con HTML, Tailwind y Alpine.js · Python con FastAPI y Pydantic · PostgreSQL · IA con Scaleway Generative APIs (París: DeepSeek V4 Flash y Whisper) · Docker Compose y nginx.

## Arranque

```bash
cp .env.example .env                               # rellena las contraseñas; sin SCW_SECRET_KEY la IA funciona en modo simulado
python scripts/generar_claves_certificado.py       # una sola vez: claves para firmar los certificados
docker compose up -d --build
```

Abre http://localhost:8080. La API está documentada en http://localhost:8080/api/docs.

## Tests

```bash
docker compose exec backend python -m pytest tests -q -p no:cacheprovider   # backend, con PostgreSQL
node --test frontend/tests/                                                 # frontend
uv run --project backend python scripts/verificar.py                        # capa de IA: linter, secretos y tests
```

## Estructura

```
frontend/   PWA: pantallas HTML, CSS y JavaScript (Alpine.js)
backend/    API FastAPI (app/) y capa de IA (app/ia/)
agentes/    instrucciones (prompts) de cada agente de IA
datos/      catálogo del curso (catalogo.json), transcripciones y contenido
scripts/    procesar el catálogo, preparar la demo, claves y demo de certificados, evaluación de agentes
tests/      tests del backend (tests/ia: capa de IA)
nginx/      proxy: sirve el frontend y manda /api al backend
docs/       especificaciones y decisiones
```

## Documentación

- [SPEC.md](SPEC.md): problema, historias de usuario, agentes, coste y alcance.
- [docs/decisiones.md](docs/decisiones.md): decisiones técnicas y de producto.
- [docs/IA-INTEGRACION.md](docs/IA-INTEGRACION.md): cómo se conecta la capa de IA. Los prompts están en [agentes/](agentes/README.md).
- [docs/DESIGN.md](docs/DESIGN.md): sistema de diseño.
- [docs/MONTANA.md](docs/MONTANA.md): montaña, personaje y recompensas.
- [docs/CERTIFICADOS_VERIFICABLES.md](docs/CERTIFICADOS_VERIFICABLES.md): certificados firmados y su verificación.
- [docs/CERTIFICADO.md](docs/CERTIFICADO.md): especificación del certificado visual con el montañista (aún no implementado).
- [docs/API-HU2.md](docs/API-HU2.md): contrato de la API de cursos e itinerario.
- [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md) y [BITACORA.md](BITACORA.md): cómo trabajamos y qué se ha hecho cada día.

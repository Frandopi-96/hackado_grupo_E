# Contrato de API de HU2

El backend sirve el catálogo local, vincula inscripciones a la sesión autenticada y guarda el itinerario personalizado. Todas las rutas siguientes requieren la cookie de sesión de HU1. El frontend solo usa estas rutas mediante `frontend/js/api.js`.

| Método y ruta | Resultado | Errores principales |
| --- | --- | --- |
| `GET /api/cursos` | `{ "inscritos": [{ "id", "titulo", "descripcion", "modulos": [{ "id", "titulo" }], "progreso" }], "disponibles": [{ "id", "titulo", "descripcion", "modulos" }] }` | `401` sin sesión |
| `POST /api/cursos/{curso_id}/inscripciones` | `{ "curso_id" }`, `201` al crear o `200` si ya existe | `401` sin sesión, `404` sin perfil o curso desconocido |
| `GET /api/cursos/{curso_id}/itinerario` | `{ "curso_id", "sesiones": [{ "dia", "modulos": [{ "id", "titulo", "tipo", "motivo", "videos": [{ "id", "titulo", "tipo", "motivo" }] }] }] }` | `401` sin sesión, `404` sin perfil o curso, `409` sin inscripción, `502` plan no válido, `503` Selector no disponible |

`tipo` es `recomendado` u `opcional`. `motivo` explica en una línea por qué aparece el módulo. `progreso` comienza en `0`; su actualización depende de las historias que registren módulos completados, fuera de HU2.

La inscripción se guarda en PostgreSQL. El itinerario se prepara al consultarlo por primera vez y se reutiliza mientras el perfil y el mapa de módulos no cambien. Para evitar dos cálculos simultáneos para la misma inscripción, la fila se bloquea durante la generación. Un cambio de perfil o catálogo hace que el siguiente acceso prepare otro itinerario. El plan se valida contra los IDs del catálogo antes de guardarse: todos los módulos deben aparecer una sola vez y los días deben ser consecutivos.

El itinerario lo prepara el **Selector de IA** (`backend/app/ia/agentes/selector.py`), a través de `backend/app/selector_hu2.py`, que adapta su respuesta a este contrato: cada módulo aparece una vez, en el día en que empieza, con sus vídeos. El Selector recibe solo los campos cerrados del perfil (`nivel`, `intereses`, `objetivo`, `disponibilidad_min`, `por_empresa`) y el id del curso. Nombre, apellidos, email, id de alumno y cookie no se incluyen. Si la IA falla, devuelve un plan por reglas, y sin `SCW_SECRET_KEY` funciona en modo simulado, sin coste. Las pruebas sustituyen el Selector por un doble.

El curso y los módulos salen de `datos/catalogo.json`, el mismo catálogo que usan la IA, el test previo (HU4) y `GET /api/catalogo`. Cada vídeo del itinerario enlaza a `/video.html?v=<id>`.

El flujo actual abre **Cursos** tras completar el formulario. `SPEC.md` indica que se abre directamente el itinerario; esta diferencia de producto queda pendiente de decisión y no se cambia al añadir el backend de HU2.

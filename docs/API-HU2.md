# Contrato de API de HU2

El backend sirve el catálogo local, vincula inscripciones a la sesión autenticada y guarda el itinerario personalizado. Todas las rutas siguientes requieren la cookie de sesión de HU1. El frontend solo usa estas rutas mediante `frontend/js/api.js`.

| Método y ruta | Resultado | Errores principales |
| --- | --- | --- |
| `GET /api/cursos` | `{ "inscritos": [{ "id", "titulo", "descripcion", "modulos": [{ "id", "titulo" }], "progreso" }], "disponibles": [{ "id", "titulo", "descripcion", "modulos" }] }` | `401` sin sesión |
| `POST /api/cursos/{curso_id}/inscripciones` | `{ "curso_id" }`, `201` al crear o `200` si ya existe | `401` sin sesión, `404` sin perfil o curso desconocido |
| `GET /api/cursos/{curso_id}/itinerario` | `{ "curso_id", "sesiones": [{ "dia", "modulos": [{ "id", "titulo", "tipo", "motivo" }] }] }` | `401` sin sesión, `404` sin perfil o curso, `409` sin inscripción, `502` plan no válido, `503` planificador no disponible |

`tipo` es `recomendado` u `opcional`. `motivo` explica en una línea por qué aparece el módulo. `progreso` comienza en `0`; su actualización depende de las historias que registren módulos completados, fuera de HU2.

La inscripción se guarda en PostgreSQL. El itinerario se prepara al consultarlo por primera vez y se reutiliza mientras el perfil y el mapa de módulos no cambien. Para evitar dos cálculos simultáneos para la misma inscripción, la fila se bloquea durante la generación. Un cambio de perfil o catálogo hace que el siguiente acceso prepare otro itinerario. El plan se valida contra los IDs del catálogo antes de guardarse: todos los módulos deben aparecer una sola vez y los días deben ser consecutivos.

Por decisión del usuario, esta fase **no implementa ni llama a ninguna API de IA externa**. El planificador local reutiliza las variantes por nivel que ya estaban en `frontend/js/hu2/datos-demo.js`. Recibe los campos cerrados del perfil (`nivel`, `intereses`, `objetivo`, `disponibilidad_min`, `por_empresa`) y los IDs y títulos de los módulos; actualmente solo `nivel` cambia la selección. Nombre, apellidos, email, ID de alumno y cookie no se incluyen. Las pruebas sustituyen el planificador por un doble. La personalización más amplia con el Selector de Mistral descrito en `SPEC.md` queda para otra fase.

El `catalogo.json` inicial reproduce el curso Python y sus cuatro módulos ya presentes en la demo. Aún no incluye los 12 vídeos ni las subsecciones previstos en `SPEC.md`. El itinerario de HU2 funciona con este alcance de contenido, sin presentar el catálogo como completo.

El flujo actual abre **Cursos** tras completar el formulario. `SPEC.md` indica que se abre directamente el itinerario; esta diferencia de producto queda pendiente de decisión y no se cambia al añadir el backend de HU2.

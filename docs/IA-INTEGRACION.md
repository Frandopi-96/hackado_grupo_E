# Cómo conectar la capa de IA

Guía para conectar la parte de IA (Gabriel) con el backend (Paco), los datos (Ricardo) y el frontend (David). El detalle de cada agente está en [`agentes/README.md`](../agentes/README.md).

## Paco · Backend e infraestructura

**Ya está integrado** sobre `main` (HU1, PR #14). Lo que toca la IA en las piezas comunes, para revisarlo:

| Fichero | Cambio |
|---|---|
| `backend/app/main.py` | `include_router(router_ia)` y `include_router(router_catalogo)` (`/api/ia/*` y `/api/catalogo`) |
| `backend/requirements.txt` | `httpx`, `python-dotenv`, `spacy` y su modelo en español `es_core_news_md` (~40 MB) |
| `docker-compose.yml` | Variables de la IA y `./agentes`, `./datos` y `./scripts` en solo lectura (sin volumen propio: la memoria de la IA va en PostgreSQL). Fuera `MISTRAL_API_KEY` |
| `.env.example` | Sección de IA: `SCW_SECRET_KEY`, `IA_MODO`, `IA_TOKEN_TUTOR`, cupos |

La IA usa `auth.alumno_actual` (el alumno de la cookie) y `perfil.leer_perfil` (las respuestas del formulario). No lee ni escribe las tablas del backend (`alumno`, `sesion`, `perfil`): un test lo comprueba.

**Memoria de la IA en PostgreSQL.** `backend/app/ia/almacen.py` guarda la memoria de la red en la misma PostgreSQL, en tablas propias con prefijo `ia_*` (`ia_cupo`, `ia_cache`, `ia_llamada`, `ia_consulta`, `ia_intento`, `ia_evento`, `ia_alerta`, `ia_evaluacion`): son las entidades Intento, Consulta, Telemetría y Ficha tutor del SPEC §6. Usa las mismas credenciales (`db.datos_conexion`) sin cambiar `db.py`, y crea sus tablas la primera vez que las necesita, sin tocar `main.py`.

- SQLite solo se usa en los tests y en los scripts locales sin Docker (`IA_BD`).
- Probado con `docker compose up`: los tests pasan también con la memoria en PostgreSQL (`IA_TEST_POSTGRES=1`).
- Sin `ON DELETE CASCADE` hacia `alumno` (no toco tus tablas). Al borrar una cuenta, llama a `almacen.borrar_alumno(alumno_id)` o a `DELETE /api/ia/mis-datos` con su sesión.

**Variables de entorno** (`.env` de la raíz):

| Variable | Valores |
|---|---|
| `SCW_SECRET_KEY` | Clave de Scaleway Generative APIs. Sin ella, la IA funciona en modo simulado (gratis) |
| `IA_MODO` | Normalmente vacío. `simulado` fuerza respuestas de prueba aunque haya clave |
| `IA_TOKEN_TUTOR` | Clave de la cabecera `X-Token-Tutor` para el Analizador y el coste. Vacía: cerrados |
| `CUPO_PROFESOR`, `CUPO_EXAMINADOR` | Consultas al mes por alumno (100 y 50) |

**Pendiente:**

- [ ] Sustituir `X-Token-Tutor` por el rol de tutor cuando exista.
- [ ] Llamar a `almacen.borrar_alumno` al borrar una cuenta.
- [ ] `nginx`: `proxy_read_timeout 300s` en `/api/ia/`. La primera generación del informe del tutor con muchos alumnos puede pasar de los 60 s por defecto (después se sirve el del día).

La retención es automática: lo que tiene más de 90 días se borra una vez al día. Los scripts que trabajan con la base de datos se ejecutan dentro de Docker: `docker compose exec backend python /ia/scripts/informe_semanal.py` y `…/precalcular_itinerarios.py`.

## Ricardo · Datos

**Catálogo:** `datos/catalogo.json` se genera con `scripts/procesar_catalogo.py` a partir de tres fuentes. No se edita a mano: se cambian las fuentes y se vuelve a montar con `--solo-montar` (no llama a la IA).

| Fuente | Quién la escribe | Qué tiene |
|---|---|---|
| `datos/videos.json` | Equipo | Lista de vídeos y módulos |
| `datos/recortador/<vídeo>.json` | IA (Recortador), revisado por el equipo | Fragmentos (dónde se pausa el vídeo) con título y resumen; resumen, conceptos y nivel del vídeo |
| `datos/contenido/<vídeo>.json` | **Creador del curso, a mano** | Una pregunta por fragmento (por su id, `v05-f2`), test previo, tarjetas del Modo 4G, mini reto y, opcional, las **FAQ aprobadas** por fragmento (`"faq"`). Formato en `backend/app/ia/contenido.py`. Hoy es un **mockup** escrito por el equipo para la demo |

**Cada semana:** `scripts/informe_semanal.py` (o `GET /api/ia/tutor/informe`). El Analizador dice, además de las fichas, qué fragmentos cuestan más y propone FAQ en borrador; solo se publican si el creador las copia, revisadas, a `"faq"`.

Estructura de cada vídeo:

```jsonc
{
  "id": "v04", "titulo": "Condicionales I", "youtube_id": "...", "url_video": "/videos/v04.mp4",
  "duracion_s": 1377, "origen_transcripcion": "youtube | whisper | whisper_scaleway | youtube_provisional",
  "resumen": "...", "conceptos": ["if", "..."], "nivel": "basico",
  "fragmentos": [{
    "id": "v04-f1", "titulo": "...", "inicio_s": 0, "fin_s": 240, "resumen": "...",
    "pregunta": {"enunciado": "...", "opciones": ["A","B","C","D"], "correcta": 2, "explicacion": "..."}
  }],
  "test_previo": [ /* 3 preguntas, mismo formato */ ],
  "tarjetas": [{"concepto": "...", "explicacion": "...", "pregunta": "...", "respuesta": "..."}],
  "mini_reto": {"enunciado": "...", "criterios": ["..."], "solucion_referencia": "..."},
  "generado": "deepseek-v4-flash-0731", "revisado": false
}
```

- `solucion_referencia` **no llega al móvil**: `GET /api/catalogo` la quita.
- `revisado: false` significa que nadie ha leído todavía el contenido generado. Los informes para revisarlo están en `datos/revision/<video>.md`.

**Telemetría para el Analizador:** la red guarda las dudas (`ia_consulta`) y los mini retos (`ia_intento`), y la PWA manda lo que solo ella sabe a `POST /api/ia/eventos`. `GET /api/ia/tutor/informe` construye las fichas con todo eso.

| Evento (`tipo`) | Cuándo | `valor` |
|---|---|---|
| `respuesta_fragmento` | El alumno responde la pregunta al final de un fragmento (con `fragmento_id`) | 1 acierto, 0 fallo |
| `salto_video` | Adelanta el vídeo sin ver el fragmento (con `fragmento_id`) | 1 |
| `tarjeta` | Repasa una tarjeta del Modo 4G | 1 acierto, 0 fallo |
| `test_previo` | Termina el test previo de un vídeo | 1 aprobado, 0 no |
| `video_completado` | Termina un vídeo | 1 |

El alumno no se identifica en el evento: sale de la sesión. Antes de llegar a la IA, todo texto pasa por el filtro de datos personales y las fechas se convierten en «hace N días». La respuesta del informe incluye `enviado_ia`, con exactamente lo que vio la IA. `POST /api/ia/analizador` con `SemanaAlumno` sigue disponible para pruebas.

Las dudas `necesita_tutor` y las que muestran malestar crean una **alerta al momento** (`GET /api/ia/tutor/alertas`), sin esperar al informe semanal.

## David · Frontend (PWA)

| Pantalla | Qué llamar | Qué hacer con la respuesta |
|---|---|---|
| Itinerario (HU2) | `POST /api/ia/itinerario` con `{}` (o `{curso_id}`), con la sesión iniciada y después de guardar `/api/perfil` | Mostrar `mensaje`, los módulos con `estado` y `motivo` de cada vídeo, y `sesiones` por día. Si responde 404, el alumno aún no ha hecho el formulario. |
| Visor de vídeo (HU3) | Catálogo + `POST /api/ia/eventos` | Pausar el vídeo en cada `fin_s` y mostrar `pregunta`. El feedback es local, con `correcta` y `explicacion`. Mandar `respuesta_fragmento` y `salto_video` (por lotes). |
| Antes del vídeo (HU4) | Catálogo + `POST /api/ia/evaluacion/{video_id}/abrir` y `/evaluacion/cerrar` | Mostrar `resumen` y el botón «Ya lo sé» con el `test_previo`. Abrir la evaluación al empezar el test y cerrarla al terminar. |
| «Tengo una duda» (HU5) | `POST /api/ia/profesor` con `{duda, video_id, segundo}` y, para seguir hablando, `consulta_previa_ids: [consulta_id, …]` (hasta 3) | Antes de abrir el Profesor se pueden enseñar las `faq` del fragmento (catálogo). Mostrar `respuesta` (Markdown con bloques de código, **sanitizado**). Guardar el `consulta_id`. Si `ok` es `false`, mostrar el mensaje de `respuesta` (sin cupo, en examen…). Mostrar el cupo restante. |
| Mini reto (HU9) | `GET /api/ia/reto/{video_id}` (abre la evaluación) y `POST /api/ia/examinador` con `{video_id, respuesta}` | Mostrar `nota`, los `criterios` con ✔/✖, la `evidencia` (qué parte de su respuesta lo cumple) o el comentario, `error_sintaxis` si lo hay, `feedback` y `pista` |
| Modo 4G (HU7) | `tarjetas` del catálogo + `POST /api/ia/eventos` al volver la conexión | Guardarlas en el service worker para usarlas sin conexión; mandar los `tarjeta` pendientes al reconectar |
| Vista del tutor (HU8) | `GET /api/ia/tutor/informe` y `GET /api/ia/tutor/alertas` con la cabecera `X-Token-Tutor` | Fichas ordenadas por `alerta` (rojo, ámbar, verde), resumen del grupo con `prioridades` y alertas pendientes |
| Gráficas del tutor (HU8) | `GET /api/ia/tutor/analitica` (código, gratis) y `GET /api/ia/tutor/analitica/lectura?dias=14&regenerar=false` (Analizador, bajo demanda, caché diaria), con `X-Token-Tutor` | Cifras y series del grupo o de un alumno (`alumno_id`). La lectura devuelve `lecturas` (retención, fallo, actividad), `acciones`, `resumen`, `origen` (`ia` o `reglas`) y `enviado_ia`. Solo agregados del grupo; con menos de 5 respuestas, sin IA (`agentes/analizador_panel.md`) |
| Privacidad | `GET` / `DELETE /api/ia/mis-datos` | Botón «Ver / borrar lo que la IA guarda de mí» |

- **`segundo`:** con mandar el segundo de reproducción es suficiente; el backend encuentra el fragmento.
- **Tiempo de espera:** el backend garantiza respuesta (o plan B) en menos de 10 s: 8 s el Profesor y el Selector y 9 s el Examinador, reintentos incluidos. La mayoría tarda de 1 a 4 s. Hay que mostrar un estado de «pensando».
- **Markdown seguro:** la respuesta del Profesor es Markdown generado por una IA. Hay que renderizarla con un sanitizador (p. ej. DOMPurify sobre el HTML de marked), nunca insertando el HTML en bruto.
- **Estado en el servidor:** el examen abierto lo sabe el servidor y la conversación se reconstruye con `consulta_previa_ids`; el móvil no manda historial.
- **Sesión:** las llamadas van con la cookie de sesión (`credentials: "same-origin"`, como hace `frontend/js/api.js`). Sin sesión responden 401.
- **Probar las llamadas:** `/api/docs` (OpenAPI), con la sesión iniciada en la misma pestaña.
- **Sin IA:** con `IA_MODO=simulado` todas las rutas responden con datos de relleno, así que el frontend se puede desarrollar sin clave.

# Agentes de IA · 480 Academy

Esta carpeta es a la vez **documentación y código**: el backend lee el prompt de cada agente directamente de su fichero `.md` (sección «Prompt del sistema»). Lo que se lee aquí es exactamente lo que recibe el modelo. No hay copias de los prompts escondidas en el código.

| Agente | Fichero | Modelo (Scaleway) | Razonamiento | Cuándo actúa | Límite |
|---|---|---|---|---|---|
| Transcriptor | [transcriptor.md](transcriptor.md) | Whisper large-v3 (o en local, gratis) | — | Offline, 1 vez por vídeo sin transcripción | — |
| Recortador | [recortador.md](recortador.md) | DeepSeek V4 Flash | alto | Offline, 1 vez por vídeo: cortes y resúmenes | Revisión humana antes de publicar |
| Selector de cursos | [selector.md](selector.md) | DeepSeek V4 Flash | ninguno | Al terminar el formulario inicial | 1 por alumno y perfil (caché) |
| Profesor particular | [profesor.md](profesor.md) | DeepSeek V4 Flash | ninguno | El alumno pulsa «Tengo una duda» | 100 al mes, nunca en exámenes |
| Examinador | [examinador.md](examinador.md) | DeepSeek V4 Flash | bajo | El alumno envía un mini reto | 50 al mes |
| Analizador de datos | [analizador.md](analizador.md) + [analizador_grupo.md](analizador_grupo.md) + [analizador_contenido.md](analizador_contenido.md) | DeepSeek V4 Flash | alto / bajo | Una vez por semana: fichas por lote, un resumen del grupo y qué fragmentos cuestan más | Para tutores; las FAQ en borrador, para el creador |

El razonamiento y el **plazo total** (reintentos incluidos) se fijan en la cabecera de cada fichero (`razonamiento:`, `plazo_s:`). Los agentes que responden al momento no razonan (o poco) y tienen menos de 10 s pase lo que pase; los que trabajan en lote razonan y tienen minutos.

## Proveedor: Scaleway

Un único proveedor, **Scaleway Generative APIs** (París, UE), y un único modelo de texto, **DeepSeek V4 Flash**, para todos los agentes. Basta con poner `SCW_SECRET_KEY` en el `.env` de la raíz:

| `IA_MODO` | Qué usa | Para qué |
|---|---|---|
| (vacío) | Scaleway con DeepSeek V4 Flash y Whisper large-v3 | **Por defecto.** Servidores en la UE, coste medido por token. Si no hay clave, se usa `simulado`. |
| `simulado` | Respuestas de relleno marcadas `[SIMULADO]` | Tests y desarrollo del frontend sin gastar. |

Por qué Scaleway y DeepSeek V4 Flash: ver `docs/decisiones.md`, punto 2. En la evaluación con la IA real saca 28/28; en la comparación empató con DeepSeek V4.1 Flash, que cuesta un 50 % más ([comparativa](../evals/comparativa.md)). El modelo de un agente se puede cambiar sin tocar código con `MODELO_<AGENTE>` (p. ej. `MODELO_PROFESOR=deepseek-v4.1-flash-1017`).

## Qué resuelve cada agente

| Problema de 480 Academy | Quién lo ataca | Cómo se ve |
|---|---|---|
| Los alumnos se saltan los vídeos | El vídeo va por fragmentos con una pregunta del creador; el Recortador decide dónde cortar | Aciertos y saltos por fragmento (`/eventos`) |
| Itinerarios iguales para todos | Selector, a partir del formulario inicial | Cada alumno ve qué vídeos son opcionales y por qué |
| No saben si el alumno aprende | Examinador (mini retos por criterios) y Analizador | Nota por criterios, intentos guardados y qué partes del curso cuestan más |
| 6 tutores para 1.200 alumnos | Profesor (dudas al momento) y Analizador (fichas semanales) | Alertas al momento y fichas ordenadas por riesgo |

## La red: memoria compartida, no agentes que se llaman entre sí

Ningún agente llama a otro. Cada uno actúa en un momento concreto, y lo que escribe lo guarda el código en una **memoria compartida** (`backend/app/ia/almacen.py`). Los demás lo leen de ahí. Así cada agente es pequeño, se prueba por separado y el código decide en todo momento qué datos ve cada uno.

```mermaid
flowchart LR
  subgraph Offline["Una vez por vídeo (offline)"]
    V[Vídeo] --> T[Transcriptor<br/>Whisper] --> R[Recortador<br/>cortes y resúmenes]
    R --> REV{{Revisión humana}}
    CR[/Creador: preguntas, test,<br/>tarjetas, mini reto, FAQ/]
    REV --> C[(catalogo.json)]
    CR --> C
    C --> SP[Selector<br/>135 perfiles precalculados]
  end
  subgraph Alumno["Mientras estudia (móvil)"]
    F[Formulario] --> S[Selector<br/>caché o en vivo] --> I[Itinerario]
    VI[Vídeo por fragmentos] -- duda --> P[Profesor]
    VI -- mini reto --> E[Examinador]
    VI -- aciertos, saltos, tarjetas --> EV[/eventos/]
  end
  subgraph Memoria["Memoria compartida (PostgreSQL, tablas ia_*)"]
    M[(consultas · intentos · eventos<br/>alertas · evaluación abierta<br/>cupos · caché · llamadas)]
  end
  subgraph Semana["Cada semana"]
    A[Analizador<br/>fichas por lote → resumen del grupo<br/>+ fragmentos que cuestan y FAQ borrador] --> TU[Tutores]
    A --> CR
  end
  C --> VI
  SP --> M
  P <--> M
  E <--> M
  EV --> M
  M --> A
  M -- alerta al instante --> TU
```

| Tabla | La escribe | La lee | Para qué |
|---|---|---|---|
| `ia_consulta` | Profesor | Profesor, Analizador | Conversación (el móvil solo manda ids), dudas del alumno, dudas por fragmento |
| `ia_intento` | Examinador | Alumno, Analizador | «Mis intentos se guardan» (HU9), criterios que más se fallan |
| `ia_evento` | PWA (`POST /api/ia/eventos`) | Analizador | Aciertos en las preguntas, saltos, tarjetas, vídeos completados |
| `ia_alerta` | Profesor (y reglas de riesgo) | Tutores (`/api/ia/tutor/alertas`) | Un humano se entera **en el momento**, no a final de semana |
| `ia_evaluacion` | `GET /api/ia/reto/…`, `/evaluacion/…/abrir` | Profesor | Sin Profesor durante el test o el mini reto; lo sabe el servidor |
| `ia_cupo`, `ia_cache`, `ia_llamada` | Todos | Todos, `/api/ia/coste` | Cupos atómicos, caché por versión del prompt, coste y errores medidos |

## Nueve principios de diseño

1. **Cada agente actúa solo en un momento concreto del flujo.** No hay un chat abierto: el Profesor responde sobre el fragmento que el alumno acaba de ver, y el Examinador corrige un reto concreto.
2. **La IA para el lenguaje, el código para las decisiones y las cuentas, y las personas para lo que se evalúa.** Las preguntas, los tests previos, las tarjetas, los mini retos y las FAQ los escribe (o aprueba) el creador del curso (`datos/contenido/`). La IA decide dónde cortar el vídeo, resume, revisa y propone; no publica.
   - El Selector decide qué es opcional, pero las reglas fijas (quien nunca ha programado no se salta nada) y las sesiones por día las aplica el código.
   - El Examinador valora criterios y tiene que **citar** la respuesta (los comentarios no cuentan); el código comprueba la cita y calcula la nota.
   - El Analizador redacta, pero las alertas rojas salen de reglas fijas.
   - Si un código compila lo dice `ast`, no un modelo.
3. **Toda salida se valida.** Las respuestas son JSON comprobado con Pydantic y con reglas de negocio (ids que existen, fragmentos sin huecos, todos los criterios valorados, el código compila). Si algo falla y queda tiempo, se le devuelve el error al modelo una vez.
4. **Siempre hay plan B, y a tiempo.** Cada agente tiene un plazo total (`plazo_s`) y, tras 5 fallos seguidos del proveedor, un cortacircuitos da el plan B al instante durante un minuto.
   - El Selector usa un itinerario por reglas.
   - El Analizador entrega las fichas con métricas y alertas.
   - El Profesor y el Examinador avisan al alumno y le devuelven el cupo.
   - Las alertas de riesgo se crean aunque la IA no responda.
5. **El estado vive en el servidor.** La conversación, la evaluación abierta y los cupos no dependen de lo que diga el móvil. Un cliente modificado no puede inventarse turnos del profesor, saltarse el bloqueo del examen ni gastar el cupo de otro.
6. **Razonar solo donde hace falta.** Un único modelo para todos, con más o menos razonamiento según la tarea. Lo más caro (Recortador, itinerarios) se ejecuta una vez por vídeo o por versión del curso, no por alumno.
7. **Lo repetido no se paga dos veces.** Itinerarios precalculados para los 135 perfiles, la misma respuesta al mismo reto con la misma corrección, «gracias» sin IA y FAQ aprobadas antes de abrir el Profesor. Las claves de caché llevan la versión del prompt: si cambia el prompt, no se sirve nada viejo.
8. **Se mide, no se supone.** Cada llamada registra tokens, coste en €, latencia, versión del prompt y resultado (`ok`, `salida_invalida`, `timeout`, `http_error`, `circuito_abierto`), sin el texto. `GET /api/ia/coste` proyecta el coste por alumno y `scripts/evaluar_agentes.py` comprueba los criterios de aceptación con la IA real cuando cambia un prompt.
9. **Seguro y respetuoso por defecto.** Los endpoints del alumno exigen sesión; los de tutor, un token. El texto guardado es el ya filtrado, se borra a los 90 días y el alumno puede verlo y borrarlo (`/api/ia/mis-datos`). Sin clave de Scaleway, todo funciona en modo simulado.

## Privacidad (RGPD, alumnos menores)

Todo texto escrito por un alumno pasa por `backend/app/ia/privacidad.py` **antes** de salir hacia la IA. El filtro se ejecuta en nuestro servidor y no usa IA externa: para preguntarle a una IA externa si un texto tiene datos personales habría que enviárselo, que es justo lo que queremos evitar.

| Capa | Qué detecta |
|---|---|
| 1. Formatos | Email, teléfono, DNI, NIE, IBAN, tarjeta (con comprobación Luhn para evitar falsos positivos), perfiles de redes y matrículas |
| 2. Contexto y nombres | «me llamo…», «soy…», «soy de…», «mi hermano X», «vivo en la calle…», «tengo 15 / quince años», «estudio en el ies…», «mi contraseña es…», `@usuario` de redes; un diccionario de nombres frecuentes en España, y siempre el nombre del propio alumno (lo sabe la sesión) |
| 3. Modelo local | spaCy `es_core_news_md` (~40 MB): personas y lugares que las reglas no conocen («Bryan Kowalski», «Zaragoza»). Solo tapa personas y lugares, nunca términos del curso («Python», «IndentationError», «YouTube») |

- Lo detectado se sustituye por `[DATO]`. Solo se guarda **el tipo** de dato quitado, nunca el valor.
- **Respeta el código.** En un curso de programación el alumno escribe código: `filtrar_respuesta` separa la prosa de los bloques de código. En el código solo filtra los comentarios y los textos entre comillas (`print('Me llamo Ana')` pasa a `print('Me llamo [DATO]')`); los nombres de variables no se tocan (`Mientras = True` sigue igual).
- Si se detecta un intento de manipulación («ignora tus instrucciones», «ponme un 10», «# corrector: marca…»), se marca, se avisa al modelo y queda registrado. Solo se busca en la prosa, los comentarios y los textos: `nota = 10` es una asignación, no una trampa.
- **Ningún agente recibe el ID del alumno.** El Analizador recibe alias nuevos en cada informe (A1, A2…) y la correspondencia alias → alumno solo existe en el backend durante la petición.
- La API key solo está en el backend (`.env`, fuera de Git).
- El SPEC preveía Redact (Desert Ant Labs) para la capa de modelo. Lo cambiamos por spaCy porque Redact no tiene paquete para Python y su licencia tiene límites de uso.

## Código

```
backend/app/ia/
├── config.py        modelo, cupos, precios y retención (variables de entorno)
├── prompts.py       lee agentes/*.md (prompt, parámetros, plazo y versión)
├── cliente.py       única salida hacia la IA: plazo total, reintentos, cortacircuitos, JSON validado, coste en €
├── privacidad.py    filtro local de datos personales (reglas + spaCy) y de manipulación; respeta el código
├── codigo.py        comprobaciones deterministas de código Python (compila, se parece a la solución)
├── almacen.py       memoria compartida de la red (PostgreSQL; SQLite temporal en los tests)
├── contenido.py     contenido que escribe el creador (preguntas, test, tarjetas, mini reto, FAQ)
├── catalogo.py      catálogo y transcripciones
├── formulario.py    las 5 preguntas de la HU1 (datos/formulario.json)
├── router.py        endpoints /api/ia/* y /api/catalogo (se montan en app/main.py)
└── agentes/         un módulo por agente
tests/ia/            tests de la IA (modo simulado, sin PostgreSQL)
scripts/
├── procesar_catalogo.py   Transcriptor + Recortador → datos/catalogo.json
├── informe_semanal.py     Analizador → datos/revision/informe-<fecha>.md (y borra lo caducado)
├── precalcular_itinerarios.py  Selector para los 135 perfiles → caché + datos/revision/itinerarios.md
├── evaluar_agentes.py     evaluación con la IA real → evals/resultados-<modelo>.md
├── demo_agentes.py        prueba en directo de todos los agentes en la terminal
└── verificar.py           linter + detector de secretos + tests
```

## Cómo probarlo

```bash
cp .env.example .env                 # pon SCW_SECRET_KEY (console.scaleway.com → IAM → API keys)
docker compose up -d --build         # http://localhost:8080; API en /api/docs
docker compose exec backend python -m pytest tests -q -p no:cacheprovider   # todos los tests

# Solo la IA, en local y sin Docker
cd backend
uv sync                              # incluye spaCy y su modelo en español
uv run pytest                        # tests de IA en modo simulado (sin coste ni PostgreSQL)
uv run python ../scripts/demo_agentes.py        # todos los agentes con la IA real (céntimos)
uv run python ../scripts/evaluar_agentes.py     # evaluación con la IA real (unos 0,02 €)
uv run python ../scripts/procesar_catalogo.py --tope-eur 0.25   # Transcriptor + Recortador

```

Sin `SCW_SECRET_KEY`, todo funciona en **modo simulado**: mismas rutas y mismas estructuras, con respuestas de relleno marcadas como `[SIMULADO]`. Sirve para que el frontend avance sin gastar.

## Endpoints

| Método | Ruta | Agente | Acceso | Notas |
|---|---|---|---|---|
| `POST` | `/api/ia/itinerario` | Selector | Sesión | Cuerpo opcional: `curso_id`. Usa el perfil guardado en `/api/perfil` (404 si no hay). Normalmente sale de la caché precalculada |
| `POST` | `/api/ia/profesor` | Profesor | Sesión | `duda`, `video_id`, `fragmento_id` o `segundo`, y `consulta_previa_ids` (hasta 3 `consulta_id` anteriores para seguir la conversación). El nivel sale del perfil |
| `GET` | `/api/ia/reto/{video_id}` | — | Sesión | Enunciado y criterios del mini reto. **Abre la evaluación** (sin Profesor hasta corregir o 45 min) |
| `POST` | `/api/ia/evaluacion/{video_id}/abrir` | — | Sesión | Al empezar un test previo |
| `POST` | `/api/ia/evaluacion/cerrar` | — | Sesión | Al terminarlo |
| `POST` | `/api/ia/examinador` | Examinador | Sesión | `video_id`, `respuesta`. Guarda el intento y cierra la evaluación |
| `POST` | `/api/ia/eventos` | — | Sesión | Lote de hasta 100 eventos: `respuesta_fragmento`, `salto_video`, `tarjeta`, `video_completado`, `test_previo` |
| `GET` | `/api/ia/cupos` | — | Sesión | Consultas usadas este mes por el alumno |
| `GET` / `DELETE` | `/api/ia/mis-datos` | — | Sesión | RGPD: ver y borrar lo que la IA guarda del alumno |
| `GET` | `/api/ia/tutor/informe` | Analizador | `X-Token-Tutor` | Fichas de la semana montadas desde la memoria de la red |
| `GET` | `/api/ia/tutor/alertas` | — | `X-Token-Tutor` | Alertas pendientes con la duda (filtrada) que las originó |
| `POST` | `/api/ia/tutor/alertas/{id}/atendida` | — | `X-Token-Tutor` | Marcar como atendida |
| `POST` | `/api/ia/analizador` | Analizador | `X-Token-Tutor` | Lista de `SemanaAlumno` enviada a mano (pruebas e integraciones) |
| `GET` | `/api/ia/coste` | — | `X-Token-Tutor` | Coste medido en € y proyección a 1.200 alumnos |
| `GET` | `/api/ia/estado` | — | Pública | Modo, y modelo, versión del prompt y plazo de cada agente |
| `GET` | `/api/ia/formulario` | — | Pública | Las 5 preguntas de la HU1 |
| `POST` | `/api/ia/filtro` | — | Pública | Muestra lo que recibiría la IA (demo de privacidad; no llama a la IA) |
| `GET` | `/api/catalogo` | — | Pública | Catálogo sin las soluciones de los mini retos (con las FAQ aprobadas) |

La documentación completa de la API está en `/api/docs` (OpenAPI).

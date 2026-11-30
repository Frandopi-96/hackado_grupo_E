# Bitácora de trabajo · Equipo E

- **Responsable:** Gabriel
- **Equipo:** Francisco (Paco), Ricardo, Gabriel y David

---

## Sesión 1 — Lunes 23/11/2026 (10:00–14:00 · Presencial)

### Cómo trabajamos

- **Arranque en papel (10:00–10:35):** Sin ordenadores ni móviles, cerramos la hoja de acuerdos, repartimos roles base (Paco: repositorio; Ricardo: contacto con el cliente; Gabriel: bitácora) y preparamos las preguntas iniciales.
- **Primera ronda con el cliente (11:10):** Planteamos nuestras dudas y anotamos las respuestas, tanto las nuestras como las del resto de equipos.
- **Diseño en papel (11:30–12:10):** Bocetamos las pantallas móviles (login, formulario, cursos, visor de la montaña y scroll) y el diagrama de arquitectura.
- **Segunda ronda con el cliente:** Con el diseño en papel delante, resolvimos dudas más concretas para afinar la propuesta.
- **Reparto y paso a limpio (12:10–13:10):** Ya con ordenadores, abrimos una carpeta en Google Drive para redactar en paralelo antes de pasar todo a GitHub y preparamos la exposición.
- **Presentación al cliente (13:10):** Expusimos el diseño en 5 minutos con la arquitectura en papel y respondimos a las preguntas.

### Quién hizo qué

- **Ricardo:** Propuso preguntas para el cliente, dibujó el diseño inicial en papel y planteó mecánicas de gamificación.
- **Paco:** Creó el repositorio en GitHub, dio acceso al equipo, subió las fotos de los bocetos y montó la carpeta de Google Drive.
- **Gabriel:** Definió la tabla de agentes, la estimación de costes, `docs/decisiones.md` y la primera entrada de la bitácora.
- **David:** Definió parte del flujo del alumno y la respuesta a los problemas de la plataforma actual de 480 Academy.

### Problemas y ajustes

- **Alcance demasiado amplio al principio:** Separamos las historias de usuario en qué entra, si da tiempo y qué queda fuera para asegurar una demo completa el lunes 30.
- **Evitar "otro chatbot más":** Reajustamos el diseño para separar los roles de IA en agentes especializados que actúen solo en momentos clave del flujo.

---

## Martes 24/11/2026 (Trabajo asíncrono · WhatsApp y Drive)

### Quién hizo qué

- **Paco:** Pulió `SPEC.md` y `docs/decisiones.md` (apoyándose en Claude para dar coherencia al diseño), detalló la mecánica de la montaña, redactó `CONTRIBUTING.md`, unificó la arquitectura (PostgreSQL + FastAPI) y preparó el reparto de issues.
- **Ricardo:** Sintetizó los apartados de Ideas y Costes y colaboró en las historias de usuario.
- **David:** Revisó el paquete de diseño, propuso reorientar la HU7 hacia las tarjetas sin conexión (Modo 4G) y validó el alcance de costes.
- **Gabriel:** Avanzó en la documentación de IA y el borrador del stack tecnológico, y actualizó la bitácora con el trabajo del lunes y del martes.

### Problemas y ajustes

- **Encaje de la HU7:** David vio que la historia original quedaba descolgada; acordamos sustituirla por las tarjetas de repaso sin conexión (Modo 4G).
- **Dudas de alcance y organización:** Aclaramos en equipo que el presupuesto cubre solo los costes de IA (no el desarrollo completo), concretamos cómo bajar cada historia de usuario a una issue de GitHub y revisamos cómo servir los vídeos de YouTube de muestra en el prototipo.

---

## Miércoles 25/11/2026 (Trabajo asíncrono · Cierre de documentación)

### Quién hizo qué

- **Paco:** Añadió el certificado de fin de curso al `SPEC.md` y dejó comentarios de mejora para cerrar (HUs, costes y redacción).
- **David:** Revisó y reformuló el punto 3 de `docs/decisiones.md` para centrarlo en transformar el vídeo tradicional en una experiencia interactiva, personalizada con IA y gamificada.
- **Gabriel:** Propuso dar mayor peso estratégico a la IA en las decisiones como parte principal del proyecto.
- Entre todos revisamos la documentación y decidimos empezar ya con el desarrollo del proyecto.

### Problemas y ajustes

- **Incoherencia en `docs/decisiones.md` (punto 3):** David detectó que las alternativas redactadas inicialmente no cuadraban con nuestro formato en scroll. Lo reenfocamos en equipo para destacar la integración no intrusiva de la IA y la gamificación.

---

## Jueves 26/11/2026 (Trabajo asíncrono · Primer código)

### Quién hizo qué

- **Paco:** Subió la documentación y las imágenes al repositorio, creó con `gh` las 11 issues del backlog (con persona asignada, prioridad y estimación) y envió el enlace del repositorio a 480. Montó el esqueleto con Docker Compose (PR #12) y la HU1: registro, login y formulario inicial (PR #14). Las dos están fusionadas en `main`.
- **Gabriel:** Empezó la capa de IA en la rama `feature/agentes-ia`: los agentes, sus instrucciones en `agentes/*.md`, el filtro de datos personales, los cupos y los tests. Sacó las transcripciones de los 12 vídeos de YouTube.
- **David:** Creó la primera versión de `AGENTS.md`, con las instrucciones de trabajo para los agentes: contexto del proyecto, stack, separación de responsabilidades, pruebas, seguridad y flujo de colaboración.

### Problemas y ajustes

- **La API de Mistral ya no es gratuita:** pide una recarga mínima de 10 €. Probamos modelos en local como solución temporal.
- **Primer commit directo a `main`:** el repositorio estaba vacío y no se podía abrir un pull request. Desde entonces seguimos el flujo de ramas y pull requests de `CONTRIBUTING.md`.
- **nginx se caía si el backend no estaba listo:** se configuró para buscar el backend en cada petición.
- **HTTPS para la PWA:** instalar la app y usarla sin conexión (Modo 4G) solo funciona con HTTPS, y desde el móvil se entra por HTTP. Queda como issue, ligada a la HU7.

---

## Viernes 27/11/2026 (Trabajo asíncrono · IA en la nube e integración)

### Quién hizo qué

- **Gabriel:**
    - Pasó la IA a **Scaleway** (París, UE), con **DeepSeek V4 Flash** para los agentes y **Whisper** para transcribir.
    - Añadió **spaCy** al filtro de datos personales.
    - Unió la IA con el backend de `main`: usa la sesión y el perfil de la HU1.
    - Pasó los 12 vídeos por el Recortador (0,18 €).
    - Decidió que las preguntas, los tests, las tarjetas y los mini retos los escriba el creador del curso y no la IA: el Recortador solo corta y resume. Escribió un contenido de ejemplo para los 12 vídeos.

### Problemas y ajustes

- **Redact no funciona con Python:** usamos spaCy en su lugar.

---

## Sábado 28/11/2026 (Trabajo asíncrono · Revisión de la IA)

### Quién hizo qué

- **Gabriel:**
    - Revisó la capa de IA.
    - Ahora se guardan en PostgreSQL, como pide el SPEC, las dudas, los intentos y las alertas para los tutores.
    - El Analizador dice además cada semana qué partes de los vídeos cuestan más.
    - Probó los agentes con la IA real (0,016 €) y corrigió cuatro fallos: el filtro tapaba «Ejemplo» como si fuera un nombre, el Examinador veía un error de sintaxis que no existía, el Profesor enseñaba código de un tema aún no visto y había un bloqueo con muchas peticiones a la vez.
    - Pidió una revisión independiente y corrigió lo que encontró: datos de menores que se escapaban del filtro (`@usuario`, «quince años»), el nombre del propio alumno, la caducidad de la caché y el informe del tutor, que se pagaba en cada recarga.
    - Repitió la evaluación con la IA real tras los cambios: 28/28. La primera pasada destapó que el plan B del Examinador devolvía una respuesta incompleta y que el Profesor aún escribía código de un tema no visto; los dos están corregidos. Gasto: 0,035 €.
    - Probó la aplicación completa con `docker compose up`: los 163 tests pasan dentro de Docker, con PostgreSQL.
- **Ricardo:**
    - Diseñó en ramas propias el formato de `catalogo.json` (con modelos Pydantic y 44 tests) y la telemetría (49 tests).
    - Al ponerse al día con `main` vio que la capa de IA de Gabriel ya cubría casi todo, así que aparcó las dos ramas. Las reglas de estados de la telemetría se reaprovecharon en la HU6.

### Pendiente

- Revisar el contenido de ejemplo de los 12 vídeos.
- Pantallas de la IA en el frontend (David).
- Confirmar el contrato de tratamiento de datos (DPA) de Scaleway.

---

## Domingo 29/11/2026 (Trabajo asíncrono · Revisión e integración)

### Quién hizo qué

- **Paco:**
    - Revisó y aprobó la capa de IA (PR #15): 163 tests en Docker.
    - Timeout de nginx de 600 s para el informe del tutor, que encadena varias llamadas a la IA (hasta ~540 s).
    - Borrar cuenta (RGPD): borra al alumno, su perfil, sus sesiones y sus datos de la IA. Pide la contraseña otra vez.
    - HU4: resumen del vídeo y test previo para saltarlo, corregido en el servidor y sin IA. Para aprobar hay que acertar las 3 preguntas. Si suspende, no se le dan las respuestas.
- **Ricardo:**
    - Revisó los PR #16 a #20 de Paco (ya fusionados) y recomendó aprobarlos todos, con dos mejoras para después: en la HU4, al suspender se ve qué preguntas se acertaron, así que cualquier test se aprueba en 4 intentos como mucho; y en el túnel, fijar la versión de la imagen de cloudflared.
    - HU6 (backend de la montaña): `GET /api/cursos/{curso_id}/progreso` y `POST /api/personaje/equipar`. El progreso no se guarda: se calcula a partir de `video_completado`, las recompensas de `datos/catalogo.json` y los módulos opcionales del itinerario, sin IA ni datos personales. Solo se guarda qué objetos tiene equipados cada alumno, y se borra con la cuenta.
    - 31 tests nuevos: 212 tests pasan en Docker. Pasó el contrato de los endpoints a David para conectar la pantalla de la montaña.

- **David:**
    - Implementó la HU2: catálogo de cursos, inscripción e itinerario personalizado, con sus contratos de API, persistencia y pruebas de backend y frontend.
    - Unificó el diseño visual del registro, login, formulario, cursos e itinerario y actualizó `docs/DESIGN.md`.
    - Desarrolló el prototipo frontend de la montaña y el montañista (HU6), con cuatro paradas, estados de los módulos, recompensas y objetos equipables.
    - Preparó escenarios de demostración y pruebas de la montaña. La conexión con el backend real se realizó posteriormente.

### Problemas y ajustes

- **El catálogo público envía las respuestas del test previo al móvil:** se deja comentado en el PR de la HU4 para corregirlo en `/api/catalogo`.
- **Al cambiar de rama, el backend perdía las carpetas montadas** (`agentes/`, `datos/`): se soluciona con `docker compose up -d --force-recreate backend`.
- **Trabajo duplicado:** las ramas de catálogo y telemetría de Ricardo repetían lo que ya había hecho Gabriel, porque no se avisó antes de empezar.
- **La montaña solo avanza con el test previo:** hasta que esté la HU3, nada marca un vídeo como visto.
- **Id del curso distinto:** la HU2 y la pantalla de la montaña usan `python`, y el catálogo usa `python-intro`. Hay que unificarlo antes de fusionar.
- **La pantalla de la montaña usa datos de demo:** falta conectarla con los endpoints de la HU6.

## Lunes 30/11/2026 (Día de la demo)

### Qué se hizo

- Reto obligatorio en cada módulo y test final del curso, que da acceso al certificado.
- Itinerario con módulos recomendados u opcionales según el perfil.
- Panel del tutor con gráficas, y el Analizador que las interpreta.
- Montaña con el siguiente paso claro, navegación a «Mis cursos» desde todas las pantallas y barra de progreso real.
- Datos de prueba y scripts para preparar la demo.

### Problemas y ajustes

- El Profesor a veces decía que estabas en un examen cuando no lo estabas: corregido.
- Revisamos la demo con subagentes y cada fallo encontrado acabó en un test.

---

## Lunes 30/11/2026 (Hackatón · Certificados verificables)

### Nuevo requisito y respuesta del cliente

- **Requisito:** las empresas quieren un certificado digital verificable para comprobar que sus empleados acaban de verdad los cursos.
- **Ronda con los clientes (11:00):** solo necesitan la persona, el curso y la fecha de emisión. La fecha sirve para que quien lo verifica decida si el certificado está desactualizado.

### Quién hizo qué

- **Ricardo (con Claude Code):**
    - Certificados verificables para empresas: JWT firmado con Ed25519 (EdDSA), PDF con QR, página `/verificar` (verde o rojo), ruta corta `/verificar/{id}`, JSON en `/api/verificar` para integraciones, clave pública en `/.well-known/certificados-pubkey` y lista de revocación (columna `revocado`).
    - Pantalla `certificados.html` con «Descargar PDF» y «Añadir a LinkedIn». Script `scripts/demo_certificado.py` para la demo.
    - 11 tests nuevos: 235 tests pasan en Docker.
    - `README.md` del proyecto y `docs/CERTIFICADOS_VERIFICABLES.md` con el detalle técnico y el guion de la demo.

### Decisiones

- **Firma:** JWT con Ed25519. El payload solo lleva id, nombre, curso y fecha de emisión, que sale destacada en el PDF y en la página. Sin caducidad.
- **Sin empresa ni porcentaje visto:** los alumnos ya vienen de su empresa, y el cliente solo pidió persona, curso y fecha.
- **Criterio para emitir:** test final aprobado (HU10). Como solo se puede abrir con todos los módulos completados, aprobarlo implica haber completado el curso. Se configura en `CRITERIOS`, en `backend/app/certificados.py`. Hasta el merge con main se exigían todos los vídeos, porque aún no existía el test final.
- **QR del PDF:** apunta a la URL corta `/verificar/{id}` para que se escanee con facilidad. La URL larga `?t=<JWT>` se usa para enseñar la manipulación.
- **Integración con empresas:** endpoint JSON `GET /api/verificar?t=<JWT>`, que devuelve `{"valido", "motivo", "datos"}`, para que lo usen desde su software.
- **Revocación, LinkedIn y menores:** un certificado revocado da «no válido» con el motivo. El botón «Añadir a LinkedIn» abre el formulario de certificaciones ya relleno. Nunca se emite a menores.
- **Convive con `docs/CERTIFICADO.md`:** aquel es el certificado visual para compartir (PNG con el montañista); este es el que una empresa verifica con la firma. Comparten el formato del código (`XXXX-XXXX`).
- **Acceso:** botón «Mis certificados» en `cursos.html`, la pantalla a la que lleva el login.
- **Privacidad:** solo emite el propio alumno, con sesión. El JWT va firmado pero no cifrado: quien tenga el QR o el enlace ve el nombre y el curso, que es justo lo que hay que verificar. Nada pasa por la IA. El PDF solo lo descarga su alumno.
- **Claves:** `scripts/generar_claves_certificado.py` las crea en `claves/` (en `.gitignore`); docker-compose monta la carpeta en solo lectura. Cambiarlas invalida todos los certificados emitidos.

### Integración

- Merge de `main` en `feature/certificados-verificables`, sin rebase, para no reescribir commits ya subidos. Hubo conflictos en `.gitignore`, `backend/app/main.py` y `BITACORA.md`, y se resolvieron manteniendo lo de main y añadiendo lo de certificados. Después: 274 tests de backend (en la pila `-p app`) y 57 de frontend en verde.
- La rama se fusionó en `main` con el PR #27.

### Problemas y ajustes

- **`uv` no está instalado en el portátil:** no se pudo actualizar `uv.lock` ni pasar el linter.
- **`BASE_URL` es fija:** la URL de trycloudflare cambia en cada arranque, así que hay que actualizar `.env` y recrear el backend antes de la demo.
- **El túnel cloudflared no conecta desde la red de clase:** bloquea el puerto 7844 (UDP y TCP), que es el que usa cloudflared. Hay que conectar el portátil al hotspot del móvil o usar la IP local en la misma wifi.

### Pendiente

- Actualizar `uv.lock` con `cd backend && uv sync` y pasar `scripts/verificar.py`, en un equipo con `uv`.
- Emitir el certificado automáticamente al aprobar el test final. Ahora el alumno lo pide desde «Mis certificados».

---

## Lunes 30/11/2026 (Trabajo asíncrono · Pruebas y revisión)

### Quién hizo qué

- **David, con apoyo de Codex:**
    - Revisó la web desplegada y contrastó su funcionamiento y navegación con el SPEC y la documentación del proyecto.
    - Probó con una cuenta ficticia el registro, login, formulario, dos perfiles distintos, itinerarios, los 12 tests previos, profesor IA, tarjetas de repaso, progreso y recompensas.
    - Comprobó la persistencia al recargar, el bloqueo del profesor durante los exámenes y el filtrado de datos personales ficticios antes de enviarlos a la IA.
    - Revisó la interfaz en móvil, tablet y escritorio y clasificó las incidencias por prioridad.
    - Añadió nueve casos de regresión en una corrección local del progreso. La verificación local dio 283 pruebas de backend aprobadas y una omitida, además de 57 pruebas de frontend aprobadas.
    - Verificó la corrección en navegador a 375, 768 y 1440 píxeles, utilizando una pila Docker aislada con IA simulada.

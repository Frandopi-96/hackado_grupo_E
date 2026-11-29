# PLAN · HU6 (backend): montaña, progreso y recompensas

Rama: `feature/hu6-progreso`, creada desde `main` (`3452c1c`, 29/11/2026). Responsable: Ricardo (datos).

## 1. Alcance

**Entra:** API para leer la montaña de un curso y para equipar objetos del montañista, con sus tests.

**No entra:** la pantalla de la montaña (David, frontend), marcar vídeos como vistos (`via='video'`, es la HU3), la vista del tutor (MONTANA §9, HU8), cambios en `backend/app/ia/`, `datos/`, `db.py` u otros archivos ajenos. Única línea en un archivo existente: `app.include_router(progreso.router)` en `main.py` (autorizada).

**HU4:** ya está fusionada en `main` (PR #18). Se usa su tabla `video_completado` tal cual, sin cambiarla.

## 2. Fuentes

| Fuente | Qué se toma |
|---|---|
| SPEC §4, HU6 | Paradas = módulos; objeto al cerrar cada módulo; insignia en la cima; equipar objetos desbloqueados |
| MONTANA §7.1 | Recompensas en `recompensas` de `datos/catalogo.json` |
| MONTANA §7.2 | Contrato `GET /api/cursos/{curso_id}/progreso` y `POST /api/personaje/equipar` |
| MONTANA §7.3 | Reglas de estados y de módulos opcionales |
| SPEC §6 | Entidad "Recompensas y personaje": nunca sale hacia la IA |
| `db.py` / `videos.py` | `video_completado (alumno_id, video_id, via 'test'|'video', completado_en)` |
| `feature/telemetria` | Modelo `ProgresoCursoOut` y sus validaciones de secuencia (adaptado) |

## 3. Reglas de cálculo

Todo se **calcula** en cada petición a partir de `video_completado`, el catálogo y el itinerario. No se guarda el progreso (evita que se desincronice).

1. **Vídeo hecho:** hay fila en `video_completado` para el alumno (por test o viéndolo; da igual la vía).
2. **Vídeo opcional:** el itinerario del alumno (HU2) lo marca como `opcional`.
3. **Módulo hecho:** todos sus vídeos están hechos o son opcionales.
   - Si **todos** sus vídeos son opcionales (módulo opcional) y no los ha hecho todos, el módulo cuenta como hecho pero está **saltado**: no desbloquea objeto (MONTANA §7.3).
   - Si hace todos los vídeos de un módulo opcional, sí desbloquea el objeto.
4. **Estados (en orden):** los módulos hechos del principio son `completado`; el primero que no está hecho es `actual`; el resto, `bloqueado` (aunque estén hechos, ver D3).
5. **Objeto desbloqueado:** su módulo (según `recompensas`) está `completado` y no `saltado`.
6. **Equipado:** el alumno lo ha equipado y está desbloqueado. Al desbloquearse empieza **sin equipar** (la hoja de MONTANA §5 ofrece "Equipar" o "Más tarde").
7. **Insignia:** el módulo de la recompensa con `"insignia": true` está `completado` (con la regla 4, eso es estar en la cima). Se consigue aunque ese módulo se haya saltado por opcional (ver D4).

## 4. Endpoints

Los dos usan la sesión de la HU1 (`auth.alumno_actual`, cookie `sesion`): sin sesión, 401. El alumno **nunca** se pasa por parámetro, así que solo se puede leer y cambiar lo propio.

### 4.1 `GET /api/cursos/{curso_id}/progreso`

`curso_id` del catálogo (hoy, `python-intro`). Si no existe, 404.

```json
{
  "curso_id": "python-intro",
  "modulos": [
    {"id": 1, "titulo": "Primeros pasos", "estado": "completado", "saltado": false, "videos_completados": 3, "videos_total": 3},
    {"id": 2, "titulo": "Control de flujo", "estado": "actual", "saltado": false, "videos_completados": 1, "videos_total": 3},
    {"id": 3, "titulo": "Estructuras de datos", "estado": "bloqueado", "saltado": false, "videos_completados": 0, "videos_total": 3},
    {"id": 4, "titulo": "Funciones y ficheros", "estado": "bloqueado", "saltado": false, "videos_completados": 0, "videos_total": 3}
  ],
  "modulo_actual": 2,
  "objetos": [
    {"id": "botas", "nombre": "Botas de montaña", "modulo": 1, "desbloqueado": true, "equipado": false},
    {"id": "camiseta", "nombre": "Camiseta técnica", "modulo": 2, "desbloqueado": false, "equipado": false},
    {"id": "gorro", "nombre": "Gorro", "modulo": 3, "desbloqueado": false, "equipado": false},
    {"id": "mochila", "nombre": "Mochila", "modulo": 4, "desbloqueado": false, "equipado": false}
  ],
  "insignia": false
}
```

Es el JSON de MONTANA §7.2 con campos **añadidos** (no cambia ninguno): `curso_id`, `modulo_actual` (`null` en la cima), `saltado`, `videos_completados`, `videos_total`, y `nombre` y `modulo` en cada objeto (para la hoja "¡Has desbloqueado…!" y el texto "Completa el módulo N").

### 4.2 `POST /api/personaje/equipar`

Petición (MONTANA §7.2): `{"objeto": "botas", "equipado": true}`. Campos extra prohibidos (un `alumno_id` en el cuerpo da 422).

| Caso | Respuesta |
|---|---|
| Equipar o quitar un objeto desbloqueado | 200 `{"objeto": "botas", "equipado": true, "equipados": ["botas"]}` |
| Equipar un objeto aún bloqueado | 409 `{"detail": "Completa el módulo 2 para desbloquear este objeto"}` |
| Quitar un objeto bloqueado | 200 (no hace nada; idempotente) |
| Objeto que no está en `recompensas` | 422 |

`equipados` es la lista completa de objetos equipados **y desbloqueados** del alumno, en el orden del catálogo, para que el móvil se sincronice.

El personaje es uno por alumno (MONTANA §6), así que la ruta no lleva curso. Un objeto está desbloqueado si lo está en algún curso del catálogo (hoy solo hay uno).

## 5. Datos

### 5.1 Tabla nueva `personaje_objeto`

Solo guarda lo que no se puede calcular: qué objetos ha equipado el alumno.

```sql
CREATE TABLE IF NOT EXISTS personaje_objeto (
    alumno_id      UUID NOT NULL REFERENCES alumno(id) ON DELETE CASCADE,
    objeto         TEXT NOT NULL,
    equipado       BOOLEAN NOT NULL,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (alumno_id, objeto)
);
```

- Definida en `backend/app/progreso.py` (`ESQUEMA_PROGRESO`).
- `ON DELETE CASCADE`: el borrado de cuenta (PR #17) la limpia sin cambiar `auth.py`.
- Sin texto libre ni datos personales. Nunca se envía a la IA (SPEC §6).

**Cómo se crea hoy (sin tocar `db.py`):** la primera petición de cada proceso ejecuta `ESQUEMA_PROGRESO` con `CREATE TABLE IF NOT EXISTS` en una conexión propia, igual que hace `backend/app/ia/almacen.py` con sus tablas `ia_*`.

**Cómo integrarlo en `db.py` (propuesta para Paco):**

```python
from .progreso import ESQUEMA_PROGRESO   # o copiar el SQL al final de ESQUEMA

def crear_tablas() -> None:
    with conectar() as conn:
        conn.execute(ESQUEMA)
        conn.execute(ESQUEMA_PROGRESO)
```

Después se puede quitar la creación perezosa de `progreso.py` (la función `_asegurar_tabla`).

### 5.2 Lo que se lee y no se escribe

- `video_completado` (de la HU4): solo `SELECT video_id`.
- `datos/catalogo.json`: módulos, vídeos y `recompensas`, con `backend/app/ia/catalogo.py` (solo lectura).
- Itinerario del alumno para los opcionales: ver D1.

## 6. Archivos

| Archivo | Contenido |
|---|---|
| `PLAN_hu6.md` | Este plan |
| `backend/app/progreso.py` | Router, modelos Pydantic, cálculo y `ESQUEMA_PROGRESO` |
| `tests/test_hu6_progreso.py` | Tests contra PostgreSQL (Docker), como los de la HU1 y la HU4 |
| `backend/app/main.py` | Solo `from . import … progreso` y `app.include_router(progreso.router)` |

## 7. Tests previstos

- Sin sesión: 401 en los dos endpoints. Curso inexistente: 404.
- Alumno nuevo: módulo 1 `actual`, el resto `bloqueado`, nada desbloqueado, sin insignia.
- Completar los 3 vídeos del módulo 1 (filas en `video_completado`, por test y por vídeo): módulo 1 `completado`, módulo 2 `actual`, botas desbloqueadas y sin equipar.
- Módulo a medias: sigue `actual`, con `videos_completados` correcto.
- Módulo 3 hecho con el 2 a medias: el 3 sigue `bloqueado` y el gorro no se desbloquea (D3).
- Curso completo: `modulo_actual = null`, insignia y los 4 objetos.
- Extremo a extremo con la HU4: aprobar el test previo de los 3 vídeos del módulo 1 desbloquea las botas.
- Módulo opcional saltado: `completado` + `saltado`, sin objeto; si luego hace sus vídeos, objeto desbloqueado.
- Vídeo opcional en un módulo recomendado: no bloquea el módulo (itinerario simulado real de la HU2).
- Equipar: desbloqueado → 200; bloqueado → 409; quitar → 200; objeto desconocido → 422; campo extra `alumno_id` → 422.
- Aislamiento: el progreso y los objetos de un alumno no aparecen en otro; un alumno no puede equipar objetos con el progreso de otro.
- Privacidad: la respuesta no contiene id, nombre, apellidos ni email del alumno.
- Borrar la cuenta borra sus filas de `personaje_objeto` (cascada).
- La respuesta cumple las reglas de MONTANA §7.3 (lo valida el modelo `ProgresoOut`).

## 8. Dudas y decisiones tomadas (apuntadas para revisar)

- **D1. ¿De dónde salen los opcionales?** El itinerario (HU2) **no se guarda por alumno**: `POST /api/ia/itinerario` lo genera y guarda en caché (`ia_cache`) las decisiones de la IA, con una clave que depende de las respuestas del formulario. Para no llamar a la IA desde la montaña, leo esa caché (`selector.clave_cache` + `almacen.leer_cache`) **sin generar nada**. Si no hay caché (itinerario sin generar, plan B por reglas o cambio de versión del prompt), no hay opcionales y todo cuenta como recomendado. **Riesgo:** si cambian el prompt o el catálogo, la clave cambia y un módulo opcional que contaba como saltado vuelve a aparecer como `actual` hasta que se regenere el itinerario. **Propuesta:** que la HU2 guarde el itinerario de cada alumno en una tabla (`itinerario (alumno_id, curso_id, video_id, estado)`) y la montaña lea de ahí. Depende de un detalle interno de la capa de IA (Gabi): conviene acordarlo.
- **D2. ¿Cuándo se "salta" un módulo opcional?** MONTANA dice "si el alumno lo salta". No hay acción de saltar. Decisión: un módulo opcional cuenta como saltado desde el principio, mientras no haga todos sus vídeos. Alternativa: que solo cuente al empezar el módulo siguiente.
- **D3. ¿Y si completa un módulo posterior antes que el actual?** Con la HU4 se puede aprobar el test de cualquier vídeo. MONTANA §7.3: "el primer módulo no completado es el actual; los demás, bloqueado". Decisión: el estado sigue el orden (el montañista no se salta paradas) y el objeto se desbloquea solo cuando el módulo está `completado` en ese orden. Cuando termine el actual, subirá varias paradas de golpe. El frontend tendrá que animar varias subidas seguidas (MONTANA §5 solo habla de una).
- **D4. Insignia con el último módulo opcional saltado.** Decisión: la insignia se consigue al llegar a la cima, aunque el último módulo se haya saltado. La mochila no se desbloquea en ese caso.
- **D5. Vídeos opcionales dentro de un módulo recomendado.** MONTANA solo habla de módulos opcionales. Decisión: un vídeo opcional no bloquea su módulo y el módulo sí da objeto (no es un módulo opcional).
- **D6. Nada marca todavía `via='video'`.** Hasta la HU3, la montaña solo avanza aprobando tests previos. Para la demo hay que aprobar los 12 tests (o que llegue la HU3).
- **D7. El catálogo público envía las respuestas del test previo** (`/api/catalogo`, de Gabi, no lo toco). Me afecta: cualquiera puede subir la montaña y conseguir la insignia sin estudiar. Las recompensas son simbólicas, pero el certificado (CERTIFICADO.md) se basaría en esto.
- **D8. Creación perezosa de la tabla.** Dos primeras peticiones simultáneas podrían chocar con `CREATE TABLE IF NOT EXISTS` (PostgreSQL no lo hace atómico). Es improbable y se resuelve al integrarlo en `db.py` (§5.1).
- **D9. Personaje por alumno o por curso.** MONTANA trata un solo personaje. Con varios cursos, los objetos tendrían que llevar curso. Hoy hay un solo curso: la ruta de equipar no lleva curso.
- **D10. "Puntos" y "porcentaje de avance"** (entidad Progreso del SPEC §6): siguen sin definir. No los incluyo; el frontend puede calcular el porcentaje con `videos_completados` y `videos_total`.
- **D12. Rama de la HU2 de David (`origin/feature/hu2-cursos-itinerario`, sin fusionar).** Ya choca con `main` (`db.py`, `main.py`, `itinerario.html`, `BITACORA.md`), no por la HU6. Lo que me afecta:
  - Usa el id de curso `python` y su propio `backend/app/catalogo.json`/`catalogo.py`; `main` usa `python-intro` y `datos/catalogo.json`. La montaña usa el de `main`. Hay que unificarlo antes de fusionar la HU2, o el frontend pedirá `/api/cursos/python/progreso` y recibirá 404.
  - Guarda el itinerario de cada alumno en una tabla `itinerario` con `tipo: recomendado | opcional` **por módulo**. Es justo la fuente que propongo en D1: si se fusiona, `_videos_opcionales` debería leer de ahí (un módulo opcional ⇒ todos sus vídeos opcionales) en lugar de la caché de la IA.
  - Añade `inscripcion.progreso` (0–100) que nada actualiza. Duplicaría el progreso que calcula la HU6. Propuesta: quitar la columna y calcular el porcentaje con `videos_completados`/`videos_total` de este endpoint.
  - Usa el mismo prefijo `/api/cursos` (rutas `""`, `/{curso_id}/inscripciones`, `/{curso_id}/itinerario`). No choca con `/{curso_id}/progreso`.
  - ¿La montaña debe exigir estar inscrito en el curso (409 como en su itinerario)? Hoy no, porque la inscripción no existe en `main`.
- **D11. Telemetría del Analizador:** equipar no genera evento (no es aprendizaje). La subida de módulo ya se puede deducir de los `video_completado` que manda la HU4.

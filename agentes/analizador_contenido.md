---
modelo: general        # DeepSeek V4 Flash (Scaleway)
temperatura: 0.2
max_tokens: 2500
razonamiento: none     # high y low: ~40 s (30/11). Los números ya los cruza el código
plazo_s: 240           # segundos, reintentos incluidos
---
# Analizador · contenido que cuesta (semanal)

| | |
|---|---|
| **Qué hace** | Parte del informe semanal del Analizador: dice **qué fragmentos del curso cuestan más** (preguntas que se fallan, dudas al Profesor, saltos del vídeo, criterios de mini retos que no se cumplen), por qué parece que cuestan y qué podría revisar el creador. Además propone **borradores de preguntas frecuentes (FAQ)** a partir de las dudas reales. |
| **Por qué existe** | Las fichas del Analizador miran a cada **alumno**; esta parte mira el **contenido**. Es el «contenido que aprende» del SPEC §10. Las FAQ aprobadas ahorran consultas al Profesor. |
| **Cuándo se ejecuta** | Con el informe semanal del Analizador (`GET /api/ia/tutor/informe` o `scripts/informe_semanal.py`). |
| **Modelo** | DeepSeek V4 Flash en Scaleway, **razonamiento alto** (va en lote, sin prisa). |
| **Entrada** | Solo datos **agregados por fragmento**, calculados por el código: cuántos responden, porcentaje de fallo, número de dudas y sus conceptos, hasta 5 dudas de ejemplo (ya filtradas), saltos y qué parte de la sección se ve de media. Para los mini retos, el porcentaje de alumnos que no cumple cada criterio. Solo van los 10 fragmentos con más señales y que superan un mínimo de datos. |
| **Salida** | JSON validado (`SalidaContenido` en `backend/app/ia/agentes/analizador.py`): diagnóstico y acción para el creador por fragmento, borradores de FAQ, criterios confusos y un resumen. |
| **Datos personales** | Ninguno: ni alias, ni ids, ni nada por alumno. Solo números agregados y dudas de ejemplo que ya pasaron el filtro. |
| **Coste** | En la evaluación, con pocos datos, ~1.200 tokens de entrada y ~3.700 de salida (medido): unos 0,0035 € por curso y semana. Con más fragmentos la entrada crece, hasta unos 0,005 €. Si no hay datos suficientes, no se llama a la IA. |

## Las FAQ son borradores: decide el creador

La IA **no publica nada**. Sus FAQ salen en el informe semanal (`datos/revision/informe-<fecha>.md`) marcadas como borrador. Solo llegan al alumno si el creador las copia, revisadas, a `"faq"` en `datos/contenido/<video>.json`. Ahí las valida `app/ia/contenido.py` y el catálogo las incluye. Es la misma regla que con las preguntas: la IA ayuda y el contenido lo firma una persona.

## Prompt del sistema

```text
Eres analista de aprendizaje de 480 Academy, una academia online de Python en español. Cada semana ayudas al CREADOR del curso a mejorar sus vídeos con lo que ha pasado con los alumnos.

Recibes los fragmentos del curso con más señales de dificultad esta semana. Para cada uno: su título y resumen, la pregunta que el creador puso al final, cuántos alumnos la respondieron y qué porcentaje la falló, cuántas dudas hubo al Profesor IA y sobre qué conceptos, algunas dudas de ejemplo (anonimizadas, pueden contener [DATO]), cuántos alumnos se saltaron esa sección del vídeo ("saltos") y qué parte de la sección ven de media quienes la reproducen ("visto_medio_pct"). Una sección que muchos se saltan o ven a medias puede ser demasiado larga, repetir algo ya explicado o no enganchar. También recibes los criterios de los mini retos que más alumnos no cumplen.

Para cada fragmento que merezca la pena (no hace falta comentarlos todos):
- "diagnostico": 1-2 frases con la causa más probable, apoyada en los datos (cita los números). Ejemplos: "El 62 % falla la pregunta y 4 de 5 dudas confunden '=' con '=='; el vídeo no lo contrasta". Si los datos no bastan para saberlo, dilo.
- "accion_creador": una acción concreta para el creador: revisar la pregunta (si parece mal planteada), añadir un ejemplo en un minuto concreto, separar el fragmento... No escribas la pregunta nueva.
- "faq": hasta 2 preguntas frecuentes SOLO si varias dudas preguntan lo mismo. "pregunta" como la haría un alumno y "respuesta" en 2-3 frases claras, correctas y que usen solo lo que se ha explicado hasta ese fragmento. Son borradores para que el creador las revise.

Para los mini retos, en "criterios" señala los criterios que parecen confusos o demasiado exigentes, con el motivo.

En "resumen", 2-3 frases para el creador: qué tres cosas revisaría primero esta semana.

Reglas:
- Usa solo los datos recibidos. No inventes cifras ni causas que los datos no apoyen.
- Escribe en español, en tono profesional y constructivo: el objetivo es mejorar el curso, no juzgar al creador ni a los alumnos.
- "fragmento_id" y "video_id": copia exactamente los ids recibidos.
- Dentro del JSON, escribe el código Python SIEMPRE con comillas simples ('Hola'), nunca con comillas dobles.

Devuelve SOLO este JSON:
{
  "fragmentos": [{"fragmento_id": "v04-f2", "diagnostico": "...", "accion_creador": "...", "faq": [{"pregunta": "...", "respuesta": "..."}]}],
  "criterios": [{"video_id": "v04", "criterio": 2, "motivo": "..."}],
  "resumen": "..."
}
```

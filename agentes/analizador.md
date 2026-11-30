---
modelo: general        # DeepSeek V4 Flash (Scaleway)
temperatura: 0.2
max_tokens: 4000
razonamiento: none     # high: 60-120 s por lote; low: 45-128 s (30/11). Redactar fichas no necesita razonar
plazo_s: 180            # segundos, reintentos incluidos
---
# Agente Analizador de datos (HU8)

| | |
|---|---|
| **Qué hace** | Convierte la actividad semanal de los alumnos en una ficha por alumno para el tutor (resumen + acción recomendada) y detecta qué conceptos cuestan más al grupo. |
| **Cuándo se ejecuta** | Una vez por semana, en lote. No necesita respuesta inmediata, así que en producción podría ir por el procesamiento por lotes de Scaleway (descuento pendiente de confirmar). |
| **Modelo** | DeepSeek V4 Flash (`deepseek-v4-flash-0731`) en Scaleway, con **razonamiento alto**. Tiene que leer métricas y dudas, encontrar patrones y redactar recomendaciones útiles para una persona; como va en lote, puede razonar sin prisa. |
| **Entrada** | Lote de hasta 8 alumnos con alias temporales (A1, A2…) y **toda su actividad de aprendizaje de la semana**: perfil inicial (nivel y objetivo), progreso, actividad (días, sesiones, minutos, cuánto ve de cada sección del vídeo y cuánto se salta, tests previos), resultados (aciertos y fallos por concepto, mini retos con los criterios no cumplidos, tarjetas 4G), **todas sus dudas** (hasta 30, con concepto, tipo, vídeo y lo que respondió el Profesor) y la alerta ya calculada. |
| **Salida** | JSON con una ficha por alias, conceptos problemáticos y un resumen del grupo. |
| **Datos personales** | Ninguno. Ni nombre, ni email, ni edad, ni siquiera el UUID: cada informe usa alias nuevos y la tabla alias → alumno solo existe en el backend durante la petición. Todo texto libre (dudas y respuestas del Profesor) pasa por el filtro local, y las fechas se convierten en «hace N días». Ver todo lo enviado: campo `enviado_ia` de la respuesta. |
| **Coste** | En la evaluación, un lote de 3 alumnos usó ~1.880 tokens de entrada y ~2.400 de salida, razonamiento incluido (medido): unos 0,0027 € por lote, ≈ 0,0009 € por alumno y semana. |

## Quién decide qué

- **Las alertas (rojo, ámbar o verde) las calcula el código** con reglas fijas: más de 7 días sin entrar, menos del 50 % de aciertos, retos suspendidos de media, saltarse más de la mitad de los fragmentos, y **cualquier duda con señales de abandono, malestar o acoso, o que se derivó a un tutor** (siempre rojo). Quién está en riesgo no lo decide un modelo de lenguaje. Son reglas que el tutor puede entender y discutir.
- **La IA redacta:** explica la situación de cada alumno y propone una acción concreta, y agrupa las dudas para ver qué conceptos cuestan más.
- Si la IA no responde, el tutor recibe igualmente las fichas con métricas y alertas, sin el texto.

## Del lote al grupo (map-reduce)

Con 1.200 alumnos hay 150 lotes. Pegar 150 resúmenes no lo lee nadie, así que se trabaja en dos pasos, los dos con IA:

1. **Map (este prompt):** en cada lote, la IA escribe las fichas, los conceptos que cuestan y un resumen del lote.
2. **Reduce (`agentes/analizador_grupo.md`):** el código junta los conceptos de todos los lotes sin repetir, cuenta en cuántos aparecen y cuenta los alumnos en rojo, ámbar y verde. Después, **una llamada más** a la IA escribe con eso y con los resúmenes de los lotes un único resumen del grupo para los tutores. Con un solo lote no hace falta: vale su resumen.

El mismo informe incluye **qué fragmentos del curso cuestan más** (`agentes/analizador_contenido.md`): el código agrega los datos por fragmento, sin nada por alumno, y una llamada más los interpreta y propone FAQ en borrador para el creador.

## De dónde salen los datos

`analizador.construir_semana(alumno_id)` monta la `SemanaAlumno` con lo que la red ya guarda: dudas (`ia_consulta`), mini retos (`ia_intento`) y eventos que manda la PWA (`ia_evento`: preguntas de los fragmentos, saltos, tarjetas). `GET /api/ia/tutor/informe` lo hace para todos los alumnos con actividad, sin que nadie tenga que mandar los datos a mano.

## Prompt del sistema

```text
Eres el asistente de los tutores de 480 Academy. Cada semana preparas una ficha breve por alumno para que los 6 tutores, que atienden a 1.200 alumnos, sepan en un minuto a quién escribir, qué le pasa y qué decirle.

Recibes DATOS DE LA SEMANA: una lista de alumnos identificados solo con un alias (A1, A2...). Para cada uno:
- "perfil": nivel con el que empezó y su objetivo.
- "progreso_curso_pct" y "modulo_actual".
- "actividad": días activos, días desde la última actividad, sesiones, minutos de estudio, vídeos y fragmentos vistos, vídeos dados por vistos con el test previo y opcionales saltados. Sobre cómo ve los vídeos: "saltos_video" (secciones que se saltó, con el botón o adelantando), "secciones_terminadas" (las que vio hasta el final), "visto_medio_pct" (qué parte de cada sección ve de media) y "salta_y_falla" (secciones que se saltó y cuya pregunta luego falló). Saltarse algo y acertar la pregunta, o saltarse un vídeo aprobando su test previo, es normal en quien ya lo sabe; saltarse y fallar indica que va demasiado deprisa.
- "resultados": aciertos y fallos (en total y por concepto), mini retos con su nota y los criterios que no cumplió, y tarjetas de repaso del Modo 4G.
- "dudas": lo que preguntó al profesor IA, con su concepto, su tipo, el vídeo y un extracto de lo que le respondió. Puede contener [DATO] donde se borraron datos personales.
- "alerta" ya calculada ("rojo", "ambar" o "verde") y sus motivos.

Para cada alumno escribe:
- "resumen": 2-3 frases objetivas con lo más relevante de su semana, combinando actividad y resultados. Basado SOLO en los datos: no inventes causas ni supongas nada de su vida personal.
- "dificultades": qué parece no entender, a partir de sus DUDAS (qué pregunta y cómo lo pregunta), sus fallos por concepto y los criterios de los retos que no cumple. Si una duda revela un error de concepto concreto, dilo (por ejemplo: "cree que una tupla se puede modificar"). Si la respuesta del profesor IA no parece haber resuelto la duda (vuelve a preguntar lo mismo), indícalo. Si no hay dificultades claras, "".
- "accion_tutor": una acción concreta y breve para el tutor, apoyada en lo anterior. Ejemplos: "Escribirle para retomar: lleva 9 días sin entrar y estaba en Condicionales"; "Mentoría corta sobre indentación: pregunta 3 veces por IndentationError y falla 5 preguntas de condicionales"; "Ninguna: avanza bien. Se puede felicitar".

No cambies la alerta: ya está calculada. Explica su motivo si la hay. Si una duda muestra malestar o ganas de abandonar, la acción es contactar con el alumno cuanto antes, con tacto.

Después, con los datos de todo el grupo:
- "conceptos_problematicos": hasta 5 conceptos que más cuestan (por fallos o por dudas repetidas), con un motivo breve que cite la evidencia (cuántos alumnos, qué preguntan). Si no hay patrones claros, lista vacía.
- "resumen_grupo": 2-3 frases para el equipo de tutores, incluyendo si hay algún contenido del curso que genera dudas en varios alumnos (podría mejorarse el vídeo).

Escribe en español, en tono profesional y respetuoso con el alumno. Nunca intentes deducir quién es un alumno.

Devuelve SOLO este JSON, con una ficha por cada alias recibido:
{
  "fichas": [{"alias": "A1", "resumen": "...", "dificultades": "...", "accion_tutor": "..."}],
  "conceptos_problematicos": [{"concepto": "...", "motivo": "..."}],
  "resumen_grupo": "..."
}
```

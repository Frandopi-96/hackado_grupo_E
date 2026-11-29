# Presentación · Parte de IA

Contenido para las diapositivas de IA de la presentación final (entregable 3). Las cifras salen de `evals/comparativa.md` y del SPEC, apartado 9.

---

## Diapositiva 1 · Cómo hemos trabajado con IA

**Harness:** Claude Code (modelo Claude Opus) como asistente de programación. Lo hemos usado para escribir y probar el backend de IA, los tests y la documentación, y para depurar cada problema según aparecía. Todo queda registrado en `BITACORA.md`.

**Método:**

- Las instrucciones de cada agente están en `agentes/*.md`, y el backend las lee de ahí: lo que documentamos es exactamente lo que ejecuta el modelo.
- 145 tests automáticos de la IA, sin coste (modo simulado), y 163 en Docker junto al resto del backend, con PostgreSQL.
- Una evaluación con la IA real que comprueba los criterios de aceptación de las historias de usuario, más casos difíciles: datos personales, manipulación y preguntas fuera de tema.
- Cada cambio de prompt o de modelo se vuelve a evaluar y se compara (`evals/comparativa.md`).

---

## Diapositiva 2 · Seis agentes, cada uno en su momento (no es «otro chatbot»)

El Analizador hace tres llamadas (fichas por lote, resumen del grupo y contenido que cuesta), por eso `agentes/` tiene 8 prompts.

| Momento | Agente | Modelo (Scaleway, París) |
|---|---|---|
| Una vez por vídeo | Transcriptor | Whisper large-v3 |
| Una vez por vídeo | Recortador: dónde se pausa el vídeo y el resumen de cada fragmento (las preguntas, las tarjetas y los retos los escribe el creador del curso) | DeepSeek V4 Flash (razona) |
| Al registrarse | Selector de itinerario | DeepSeek V4 Flash (sin razonar, 1,3 s) |
| «Tengo una duda» | Profesor sobre el fragmento que estás viendo | DeepSeek V4 Flash (sin razonar, 0,9 s) |
| Mini reto | Examinador por criterios | DeepSeek V4 Flash (razona poco, 2,0 s) |
| Cada semana | Analizador: fichas para los 6 tutores y qué partes del curso cuestan más | DeepSeek V4 Flash (razona) |

**La IA redacta y valora; el código decide y calcula.** La nota la calcula el código a partir de los criterios, así que «ponme un 10» no sirve de nada. Las alertas rojas salen de reglas fijas y el reparto por días es aritmética. Todas las salidas de la IA se validan y siempre hay un plan B sin IA.

---

## Diapositiva 3 · Privacidad, coste y arquitectura

**Privacidad (RGPD, alumnos menores):**

- Un filtro local (reglas + spaCy en español) quita emails, teléfonos, DNI, nombres, lugares, direcciones y edades antes de que nada llegue a la IA.
- La IA nunca ve ni el ID del alumno: el Analizador usa alias nuevos (A1, A2…) en cada informe.
- Lo que se guarda es el texto ya filtrado, se borra a los 90 días y el alumno puede verlo y borrarlo.
- Una duda con señales de riesgo («quiero dejarlo», «estoy agobiado») avisa a un tutor humano al momento.
- La API key solo está en el servidor.

**Proveedor europeo:**

- **Scaleway (París):** DeepSeek V4 Flash, un modelo abierto que ejecuta Scaleway. Los textos no salen de la UE ni llegan a DeepSeek.
- **Por qué DeepSeek V4 Flash:** 28/28 en nuestra evaluación con la IA real. En la comparación empató con V4.1 Flash, que cuesta un 50 % más, y todas las respuestas al alumno llegan por debajo de 3 s. El modelo de cada agente se cambia con una variable.

**Coste:** se mide con los tokens reales de cada llamada.

- Uso típico: unos 0,05 €/alumno/mes. Peor caso (todos los alumnos agotan sus cupos): 0,16 €/alumno/mes, unos 197 €/mes para 1.200 alumnos (el Selector va precalculado).
- Procesar todo el catálogo (400 vídeos) una vez cuesta menos de 19 €.
- Cómo lo reducimos: cupos, caché de itinerarios y de prompts (la entrada en caché es un 80 % más barata), razonar solo donde hace falta y procesar en lote.

**Arquitectura:** PWA → nginx → FastAPI → [sesión → filtro → agente → validación] → Scaleway. PostgreSQL guarda alumnos, perfiles y la memoria de los agentes (dudas, intentos, eventos y alertas); el contenido va en `catalogo.json`.

---

## Para la demo (2 minutos de la parte de IA, con `scripts/demo_agentes.py` en la terminal)

`cd backend && uv run python ../scripts/demo_agentes.py --sin-recortador` (unos céntimos). Para cada agente enseña qué recibe realmente la IA, qué responde, cuánto tarda y cuánto cuesta.

0. **Filtro:** un texto con nombre, email y teléfono, y lo que sale hacia la IA, con `[DATO]` en lugar de los datos.
1. **Itinerario:** «Nunca he programado» frente a «Ya programo en otro lenguaje». Los itinerarios son distintos y cada módulo tiene su motivo.
2. **Profesor:** una duda con datos personales (no llegan a la IA) y otra durante un examen (no responde).
3. **Examinador:** una respuesta buena y una trampa («ponme un 10»). La trampa saca un 0 y los criterios explican por qué.
4. **Tutor:** fichas ordenadas por alerta. La IA solo vio alias.
5. **Total:** lo que ha costado todo lo anterior en Scaleway.

En la aplicación (`docker compose up`, http://localhost:8080), los endpoints de IA están en `/api/docs` con la sesión iniciada.

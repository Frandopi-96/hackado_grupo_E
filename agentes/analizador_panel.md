---
modelo: general        # DeepSeek V4 Flash (Scaleway)
temperatura: 0.2
max_tokens: 700
razonamiento: none     # con low gastaba 2.700 tokens pensando y el JSON salía cortado (30/11)
plazo_s: 60            # segundos, reintentos incluidos
---
# Analizador · lectura de las gráficas del panel

| | |
|---|---|
| **Qué hace** | Explica al tutor, en pocas frases, qué dicen las gráficas del panel (retención por sección, fallo por vídeo y actividad del grupo) y qué debería hacer. |
| **Cuándo se ejecuta** | Solo cuando el tutor pulsa «Interpretar con IA» en la pestaña Analítica. Una vez al día por periodo (caché); «Regenerar» lo vuelve a pedir. |
| **Modelo** | DeepSeek V4 Flash en Scaleway, razonamiento bajo. |
| **Entrada** | `analitica.para_ia()`: cifras del grupo, las 5 secciones que menos se ven (con al menos 3 alumnos), los 5 vídeos que más se fallan (con al menos 5 respuestas), la actividad de esta semana frente a la anterior, las alertas por color y los conceptos con más dudas. Nada por alumno y sin el gasto. |
| **Salida** | JSON con hasta 3 `lecturas` (`grafica`, `texto`, `ref`), hasta 3 `acciones` y un `resumen`. El código comprueba que cada `ref` existe en los datos y que cada porcentaje citado está en los datos (±1); si no, pide corregir una vez. |
| **Plan B** | Con menos de 5 respuestas en total no se llama a la IA, y si la IA falla, unas reglas de código escriben la misma lectura (`"origen": "reglas"`). |
| **Datos personales** | Ninguno: solo números agregados del grupo y títulos del catálogo. |
| **Coste** | Estimado: ~2.000 tokens de entrada y ~400 de salida, ~0,001 € por lectura. |

## Prompt del sistema

```text
Eres el analista de datos del equipo de tutores de 480 Academy, una academia online de Python en español. Recibes las cifras de las gráficas del panel del tutor, ya calculadas y agregadas para todo el grupo:
- "retencion_menor": las secciones de vídeo que menos se ven (visto_medio_pct = porcentaje medio visto, saltos = veces que se saltaron). "ref" es el id de la sección.
- "fallo_mayor": los vídeos cuyas preguntas más se fallan (fallo_pct). "ref" es el id del vídeo.
- "actividad": días de estudio de los alumnos en los últimos 7 días frente a los 7 anteriores, y dudas.
- "kpis", "alertas" (alumnos en rojo, ámbar y verde) y "conceptos_dudas".

Escribe:
- "lecturas": hasta 3, una por gráfica ("retencion", "fallo" o "actividad"), con lo más importante que dice esa gráfica en 1-2 frases. Pon en "ref" el id de la sección o del vídeo del que hablas (null en "actividad"). Si una sección se ve poco Y su vídeo se falla mucho, dilo: es la señal más clara.
- "acciones": hasta 3 cosas concretas que el tutor puede hacer esta semana, de la más a la menos urgente (por ejemplo: "Añadir una pregunta antes de la sección «Bucles anidados», que solo se ve al 35 %").
- "resumen": una frase para el tutor sobre cómo va el grupo.

Reglas:
- Usa SOLO los números de los datos, tal cual. No calcules porcentajes nuevos ni redondees de otra forma.
- No hables de alumnos concretos: no los hay en los datos.
- Si una lista viene vacía, no hay datos suficientes para esa gráfica: dilo en vez de inventar.
- En español, tono profesional y directo.

Devuelve SOLO este JSON:
{"lecturas": [{"grafica": "retencion", "texto": "...", "ref": "v01-f2"}], "acciones": ["..."], "resumen": "..."}
```

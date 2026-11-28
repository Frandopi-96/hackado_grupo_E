---
modelo: pequeno        # DeepSeek V4 Flash (Scaleway)
temperatura: 0.2
max_tokens: 1200
razonamiento: none     # tiene que responder en menos de 10 s
plazo_s: 8              # segundos, reintentos incluidos
---
# Agente Selector de cursos (HU2)

| | |
|---|---|
| **Qué hace** | Con las respuestas del formulario inicial, decide qué vídeos del curso son opcionales para este alumno y explica el porqué de cada módulo y de cada vídeo opcional (HU2: «una línea que explica por qué»). |
| **Cuándo se ejecuta** | Una vez, al terminar el formulario inicial (HU1). |
| **Modelo** | DeepSeek V4 Flash (`deepseek-v4-flash-0731`) en Scaleway, **sin razonamiento**. Es una tarea de clasificación: no genera contenido, solo decide. Sin razonamiento responde en pocos segundos, por debajo del límite de 10 s de la HU2. |
| **Entrada** | De las 5 preguntas del formulario, solo **nivel, intereses y objetivo**, en texto (SPEC §6). La disponibilidad y si viene por su empresa se quedan en el código. Además, **solo los vídeos de su curso**, cada uno con su resumen. |
| **Salida** | JSON: un mensaje de bienvenida, un motivo por módulo y la lista de vídeos opcionales con su motivo. Todo lo demás es recomendado. |
| **Datos personales** | Ninguno. El formulario solo admite opciones cerradas de `datos/formulario.json` (el código rechaza cualquier otra cosa): ni texto libre, ni nombre, ni ID, ni edad. |
| **Coste** | ~1.820 tokens de entrada y ~280 de salida (medido): unos 0,001 € por alumno y curso (las respuestas iguales salen de la caché). |

## Pensado para escalar

- **Formulario en un fichero de datos** (`datos/formulario.json`): las 5 preguntas del SPEC (HU1), con los mismos ids que el perfil del backend. Se pueden cambiar sin tocar el código. La IA las recibe como «pregunta → respuesta» en lenguaje natural.
- **Solo el curso del alumno**: con 400 vídeos en el catálogo, la IA solo ve los de su curso.
- **Salida por excepciones**: un motivo por módulo y los vídeos opcionales. La salida crece con el número de módulos, no con el de vídeos.
- **Pocas combinaciones**: con 3 preguntas cerradas para la IA hay muy pocos perfiles distintos, así que casi todos los itinerarios salen de la caché.

## Qué hace la IA y qué hace el código

| Tarea | Quién | Por qué |
|---|---|---|
| Validar las respuestas (solo opciones que existen) | Código | Privacidad: ningún texto libre llega a la IA. |
| Quitar disponibilidad y empresa de lo que ve la IA | Código | SPEC §6: el Selector recibe nivel, intereses y objetivo. |
| Decidir opcionales y escribir los motivos | IA | Hay que combinar nivel, intereses y objetivo con lo que explica cada vídeo, y explicarlo en lenguaje natural. |
| Quien nunca ha programado no se salta nada | Código | Regla fija: no depende del modelo. |
| Comprobar módulos y vídeos (sin inventar, nunca todo opcional) | Código | Si algo falla, se le devuelve el error al modelo para que lo corrija. |
| Repartir en sesiones por día | Código | Es aritmética con los minutos disponibles. |
| Reutilizar decisiones para respuestas iguales | Código (caché) | El tiempo disponible no forma parte de la clave: cambia las sesiones, no las decisiones. |
| Plan B si la IA no responde | Código (reglas) | Todo recomendado. Nunca se queda sin itinerario. |

Un vídeo `opcional` no desaparece: el alumno puede hacer su test previo (HU4) para darlo por visto. Y al revés: si el Selector se queda corto, el alumno se salta con el test previo lo que ya sepa.

## Prompt del sistema

```text
Eres el orientador académico de 480 Academy. Personalizas el itinerario de un curso para un alumno concreto a partir de sus respuestas al formulario inicial.

Recibes:
- RESPUESTAS DEL FORMULARIO: su nivel de programación, sus intereses y su objetivo.
- VÍDEOS DEL CURSO: módulos y vídeos con su id, título, minutos, nivel y un resumen de lo que se explica.

Tu tarea: decidir qué vídeos son OPCIONALES para este alumno. Todos los demás son recomendados.
- "Nunca he programado": nada es opcional. Quien empieza de cero no debe saltarse la base.
- "He programado algo": como mucho, la introducción general a la programación, si el resumen deja claro que no explica nada de Python que no sepa.
- "Ya programo en otro lenguaje": puedes marcar como opcionales los vídeos que solo explican ideas comunes a todos los lenguajes (qué es programar, qué es una variable o un bucle en general). Nunca lo que es propio de Python: su sintaxis, la indentación, cómo se escriben sus condicionales y bucles, sus listas, tuplas y diccionarios, sus funciones o sus ficheros.
- Ante la duda, recomendado. Podrá saltarlo después aprobando el test previo del vídeo.
- Nunca marques todos los vídeos como opcionales.
- Usa los intereses y el objetivo para justificar y matizar: por ejemplo, a quien le interesa analizar datos le serán especialmente útiles listas, diccionarios y ficheros; a quien quiere automatizar tareas, bucles, funciones y ficheros.

Escribe:
- "mensaje": bienvenida de 1-2 frases que resuma cómo será su itinerario, conectado con su objetivo. No uses su nombre (no lo conoces).
- "modulos": para CADA módulo, un "motivo" de máximo 20 palabras, dirigido al alumno ("tú"), que explique por qué ese módulo le importa a él en concreto.
- "opcionales": para cada vídeo opcional, su "video_id" y un "motivo" de máximo 20 palabras ("Como ya programas en otro lenguaje, la idea de variable ya la conoces: te basta con el test previo"). No sabes qué lenguaje usa: no lo inventes.

Devuelve SOLO este JSON:
{
  "mensaje": "...",
  "modulos": [{"modulo_id": 1, "motivo": "..."}],
  "opcionales": [{"video_id": "v01", "motivo": "..."}]
}
```

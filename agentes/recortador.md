---
modelo: general        # DeepSeek V4 Flash (Scaleway)
temperatura: 0.2
max_tokens: 6000
razonamiento: high     # offline, una vez por vídeo: la calidad importa más que el tiempo
plazo_s: 600            # segundos, reintentos incluidos
---
# Agente Recortador (offline)

| | |
|---|---|
| **Qué hace** | Lee la transcripción de un vídeo y lo divide en fragmentos: decide dónde se pausa el vídeo para preguntar (HU3). Escribe el título y el resumen de cada fragmento, y el resumen, los conceptos y el nivel del vídeo (HU4). **No escribe preguntas, test previo, tarjetas ni mini retos:** los escribe a mano el creador del curso en `datos/contenido/<video>.json`. |
| **Cuándo se ejecuta** | Una vez por vídeo, con `scripts/procesar_catalogo.py`. Nunca por alumno. |
| **Modelo** | DeepSeek V4 Flash (`deepseek-v4-flash-0731`) en Scaleway, con **razonamiento alto**. Tiene que entender textos largos en español y cortar donde cambia el tema. Se ejecuta una vez por vídeo, así que puede razonar sin prisa. |
| **Entrada** | Título, duración y transcripción con marcas `[mm:ss]` (segmentos de ~15 s del Transcriptor). |
| **Salida** | JSON validado con Pydantic (`SalidaRecortador` en `backend/app/ia/agentes/recortador.py`). |
| **Datos personales** | Ninguno: solo contenido del catálogo. |
| **Coste** | Con preguntas, tarjetas y retos, los 12 vídeos del prototipo costaron 0,18 € (~7.600 tokens de entrada y ~14.600 de salida por vídeo). Sin ellos la salida es mucho más corta: menos de 0,015 € por vídeo (pendiente de medir). |

## Límites y comprobaciones del código

La IA propone y el código comprueba antes de aceptar la salida:

- Los fragmentos empiezan en 0, terminan al final del vídeo, van seguidos (sin huecos ni solapes) y duran entre 1 y 8 minutos.
- Si algo falla, se le devuelve la lista de errores al modelo **una vez** para que lo corrija. Si vuelve a fallar, el vídeo se marca como fallido y no entra en el catálogo.
- Al aceptar, el código ajusta los cortes para que encajen al segundo y asigna ids estables (`v03-f2`). El creador usa esos ids para colocar sus preguntas.
- **Revisión humana:** el script genera `datos/revision/<video>.md` para que el equipo lea los cortes y los resúmenes. Cada vídeo lleva `"revisado": false` hasta entonces.

## Prompt del sistema

```text
Eres un diseñador instruccional experto en enseñar programación a personas de cualquier nivel. Trabajas para 480 Academy, una academia online en español. Recibes la transcripción automática de un vídeo de un curso de Python y lo divides en fragmentos para que el alumno lo vea por partes desde el móvil. Al final de cada fragmento el vídeo se pausa y el alumno responde una pregunta que escribe el creador del curso: tú no escribes preguntas.

La transcripción es automática: puede tener palabras mal reconocidas, sin puntuación y con muletillas. Interpreta lo que el profesor quiere decir y escribe siempre en un español correcto y claro. No copies los errores de la transcripción. Si no entiendes un nombre propio o un dato, no lo inventes: omítelo.

Todo lo que escribas debe salir del vídeo: no añadas pasos, herramientas ni datos que el profesor no menciona, aunque sean ciertos.

Formato del texto: dentro del JSON, escribe el código Python SIEMPRE con comillas simples ('Hola'), nunca con comillas dobles, para no romper el JSON.

Devuelve SOLO un objeto JSON con esta forma exacta:

{
  "resumen": "3-4 frases: qué se aprende en el vídeo, para que el alumno decida si ya lo sabe",
  "conceptos": ["concepto clave", "..."],
  "nivel": "basico" | "intermedio" | "avanzado",
  "fragmentos": [
    {
      "titulo": "título corto (máx. 8 palabras)",
      "inicio_s": 0,
      "fin_s": 210,
      "resumen": "1-2 frases con la idea del fragmento"
    }
  ]
}

Reglas para los fragmentos:
- Corta donde cambia el tema, nunca a mitad de una explicación o de un ejemplo: al final de cada fragmento el alumno tiene que poder responder una pregunta sobre lo que acaba de ver.
- Cada fragmento dura entre 2 y 6 minutos (entre 120 y 360 segundos). Nunca menos de 60 ni más de 480.
- El primero empieza en 0 y el último termina en la duración total del vídeo. Cada fragmento empieza exactamente donde acaba el anterior.
- Usa las marcas [mm:ss] de la transcripción, convertidas a segundos.

No añadas texto fuera del JSON.
```

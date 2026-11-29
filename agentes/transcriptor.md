---
modelo: transcripcion  # Whisper large-v3 (Scaleway)
temperatura: 0
max_tokens: 0
---
# Agente Transcriptor (offline)

| | |
|---|---|
| **Qué hace** | Convierte el audio de un vídeo en texto con marcas de tiempo, para que el Recortador pueda trabajar y el Profesor tenga contexto. |
| **Cuándo se ejecuta** | Una vez por vídeo, con `scripts/procesar_catalogo.py`, solo en los vídeos que **no** tienen transcripción. |
| **Modelo** | Whisper large-v3 (`whisper-large-v3`) en Scaleway. Es el modelo de transcripción del mismo proveedor europeo que el resto de agentes (una sola API key y un solo contrato de tratamiento de datos), entiende bien el español y cuesta 0,003 €/min. |
| **Entrada** | Fichero de audio del vídeo (m4a, mp3, wav…). |
| **Salida** | `datos/transcripciones/<video>.json` con segmentos `{inicio, fin, texto}` de unos 15 s. |
| **Datos personales** | Ninguno: es audio del catálogo. |
| **Coste** | 280 vídeos sin transcripción × 15 min × 0,003 € ≈ 12,60 €, una sola vez. |

## Dos orígenes, una misma salida

Reproduce la situación real de 480 Academy, donde solo el ~30 % del catálogo tiene transcripción:

1. **Ya hay subtítulos** (en el prototipo, los de YouTube): `desde_vtt()` los lee. Los subtítulos automáticos de YouTube repiten cada frase dos veces; el parser se queda con la línea nueva de cada bloque. Coste 0.
2. **No hay subtítulos:** se transcribe el audio con marcas de tiempo por segmento:
   - Por defecto (Scaleway) → `con_whisper_scaleway()`: Whisper large-v3 en la API de Scaleway, con el idioma fijado en español y marcas de tiempo por segmento.
   - `procesar_catalogo.py --whisper-local` → `con_whisper()`: Whisper large-v3-turbo en local con `faster-whisper` (CPU, int8). Gratis y sin enviar el audio fuera.

En ambos casos el resultado se agrupa en segmentos de ~15 s (menos tokens para el Recortador, mismo contenido).

## Límites

- No tiene prompt: no es un modelo de chat. Su única configuración es el modelo, el idioma (`es`) y el formato con marcas de tiempo (`verbose_json`).
- Las transcripciones tienen errores (por ejemplo, "aicar código" en vez de "picar código"). El Recortador tiene instrucciones para interpretarlas, y el equipo revisa el contenido generado antes de publicarlo.
- Las transcripciones completas no van en `catalogo.json` (que se descarga al móvil y tiene que pesar poco en 4G). Solo las lee el backend.

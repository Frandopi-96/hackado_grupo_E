# Comparativa de modelos

Una fila por ejecución de `scripts/evaluar_agentes.py`. Latencias medidas en el equipo indicado (en local) o contra la API. El coste de estas ejecuciones se calculaba entonces en dólares; desde el 28/11 todo el coste se mide en euros. **El modelo elegido es la última fila** (`docs/decisiones.md`, punto 2). La fila 20/22 del 28/11 se debió a un pico de latencia de Scaleway y a un fallo del propio script de evaluación con el plan B, ya corregido.

| Fecha | Proveedor | Modelo general | Modelo selector | Superadas | Selector | Profesor | Examinador | Analizador | Coste equivalente API |
|---|---|---|---|---|---|---|---|---|---|
| 26/11/2026 | Ollama local (Apple M4, 16 GB) | `ministral-3:8b` | `ministral-3:8b` | 19/23 | 47.1 s | 9.9 s | 32.1 s | 61.0 s | 0.0031 $ |
| 27/11/2026 | Scaleway (París) | `deepseek-v4.1-flash-1017` | `deepseek-v4.1-flash-1017` | 25/25 | 1.3 s | 5.1 s | 3.3 s | 7.9 s | 0.0194 $ |
| 27/11/2026 | Scaleway (París) | `deepseek-v4-flash-0731` | `deepseek-v4-flash-0731` | 26/26 | 2.6 s | 1.3 s | 3.3 s | 10.1 s | 0.0295 $ |
| 27/11/2026 | Scaleway (París) | `deepseek-v4.1-flash-1017` | `deepseek-v4.1-flash-1017` | 26/26 | 1.3 s | 0.8 s | 1.6 s | 5.0 s | 0.0255 $ |
| 27/11/2026 | Scaleway (París) | `deepseek-v4-flash-0731` | `deepseek-v4-flash-0731` | 26/26 | 1.3 s | 1.1 s | 2.4 s | 7.7 s | 0.0158 $ |
| 28/11/2026 | Scaleway, París | `deepseek-v4-flash-0731` | `deepseek-v4-flash-0731` | 20/22 | 1.3 s | 1.0 s | 4.7 s | 11.8 s | 0.0153 € |
| 28/11/2026 | Scaleway, París | `deepseek-v4-flash-0731` | `deepseek-v4-flash-0731` | 28/28 | 1.3 s | 0.9 s | 2.0 s | 9.5 s | 0.0180 € |

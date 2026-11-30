# SPEC — 480 Academy

## 1\. El alumno y su problema

Alumno particular o de empresa que busca desarrollar una habilidad, nuestro objetivo es mejorar su experiencia. Los itinerarios son iguales para todos y solo se completa el 38 % de los vídeos; además, no se mide el aprendizaje real. El acompañamiento es limitado: hay 6 tutores para unos 1.200 alumnos.

## 2\. Flujo del alumno

![Flujo del alumno en el móvil](docs/flujo-alumno.png)

### Login

Página de registro e inicio de sesión. En el registro el alumno introduce nombre, apellidos, email y contraseña. Estos datos se guardan en nuestra base de datos y nunca se envían a la IA.

### Formulario inicial del alumno

Formulario en el que el alumno indica su nivel, intereses, objetivo, disponibilidad y si hace el curso por su empresa o por su cuenta, para crear su perfil y personalizar su itinerario. No vuelve a pedir datos personales.

### Cursos

Pantalla donde el alumno puede consultar los cursos en los que está inscrito, visualizar su progreso y explorar nuevos cursos disponibles en el catálogo para inscribirse.

### Visor del curso

El progreso del curso se muestra como una montaña: cada módulo es una parada en el camino hacia la cima. Al completar un módulo, el personaje del alumno sube hasta la siguiente parada; al llegar a la cima, se consigue la insignia (*badge*) del curso. Desde aquí se ven también las estadísticas del alumno.

### Scroll

Al entrar a un módulo en un formato “diapositivas” vas *scrolleando* por las diferentes secciones y tests del curso.

## 3\. Respuesta a los problemas

- **Los alumnos saltan los vídeos:** Poner preguntas intravideo (segmentando el vídeo), antes y después, para comprobar el aprendizaje. Además, cada módulo completado hace avanzar al personaje del alumno en la montaña y desbloquea una recompensa, lo que da un motivo para no saltárselo. Por último, presentar el contenido en modo *scrolling* para que sea más sencillo y dinámico el avance.  
- **Los itinerarios son iguales para todos:** Generar un itinerario específico para cada alumno basándonos en sus preferencias obtenidas en el formulario posterior al registro.  
- **No sabemos si el alumno aprende:** Actividades durante el desarrollo de los módulos y recoger estadísticas de los tests y las actividades (entre otras cosas). Análisis de datos mediante IA.  
- **Prometemos un acompañamiento que no damos:** Utilizar la IA para tener un tutor disponible 24/7 que responda dudas, ayude y mentorice al alumno.

## 4\. Historias de usuario

| ID | Como… | Quiero… | Para… | Prioridad | Criterios de aceptación |
| :---- | :---- | :---- | :---- | :---- | :---- |
| **HU1** | Alumno | Responder un formulario inicial corto sobre mi nivel, intereses y objetivo | Que la plataforma conozca mi punto de partida | Imprescindible | Máximo 5 preguntas, usable con una mano en el móvil. No pide datos personales (ya están en el registro). Al enviarlo se guarda mi perfil y paso a mi itinerario. |
| **HU2** | Alumno | Ver un itinerario adaptado a mi perfil, repartido en sesiones por día | No repetir lo que ya domino ni perderme si empiezo de cero | Imprescindible | El itinerario se genera tras el formulario; puede tardar unos segundos y la pantalla lo indica (decisión del 30/11: mejor esperar a la IA que mostrar el itinerario genérico). Cada módulo aparece como "recomendado" u "opcional" **según el perfil del alumno** (lo decide el Selector; quien nunca ha programado lo tiene todo recomendado) con una línea que explica por qué. Un módulo opcional permite saltar sus vídeos, pero no su reto obligatorio (HU9). Dos perfiles distintos obtienen itinerarios distintos. |
| **HU3** | Alumno | Ver los vídeos divididos en fragmentos cortos con una pregunta entre cada uno | Comprobar que entiendo lo que veo antes de seguir | Imprescindible | Cada vídeo está dividido en fragmentos según el JSON del Recortador. Al acabar un fragmento aparece una pregunta tipo test. Recibo feedback inmediato (correcto o la explicación del error). Mis respuestas se guardan. |
| **HU4** | Alumno | Ver un resumen del vídeo y hacer directamente el test si ya conozco el contenido | Avanzar sobre los temas que ya domino | Imprescindible | Antes de reproducir el vídeo veo un resumen de sus contenidos y puedo elegir hacer el test. Si lo supero, el vídeo queda como completado; si no, se reproduce y puedo volver a intentarlo. |
| **HU5** | Alumno | Preguntar mis dudas a un profesor particular IA mientras estudio | Resolverlas al momento sin esperar a un tutor | Imprescindible | Responde en español (normalmente en pocos segundos; si la IA va lenta, espera y la pantalla lo indica), usando el contexto del fragmento que acabo de ver. Límite de 100 consultas al mes por alumno. No está disponible durante los exámenes. |
| **HU6** | Alumno | Ver mi progreso como una montaña con mi personaje y ganar recompensas | Mantener la motivación y saber cuánto me falta para terminar el curso | Imprescindible | El curso se muestra como una montaña donde cada módulo es una parada. Mi personaje avanza al completar cada módulo. Al cerrar un módulo desbloqueo un objeto para mi personaje (botas, camiseta, gorro...) y al llegar a la cima consigo la insignia del curso. Puedo equipar los objetos desbloqueados a mi personaje. |
| **HU7** | Alumno | Acceder a tarjetas de repaso rápidas, incluso sin conexión a Internet | Aprovechar pequeños momentos del día y reforzar mis conocimientos sin necesidad de reproducir vídeos | Deseable | El alumno puede acceder a tarjetas con conceptos y preguntas breves desde el móvil. Las tarjetas descargadas previamente pueden consultarse sin conexión. |
| **HU8** | Tutor | Recibir una ficha resumen semanal de cada alumno con alertas | Dedicar mi tiempo a los alumnos que más lo necesitan | Deseable | La ficha muestra vídeos completados, aciertos y dudas frecuentes. Marca en rojo a los alumnos con bajo rendimiento o inactivos. Los datos que analiza la IA están pseudonimizados: solo llevan un ID aleatorio, sin nombre ni email. |
| **HU9** | Alumno | Responder con mis palabras a mini retos abiertos en los puntos clave del curso y recibir una corrección | Comprobar que sé aplicar lo aprendido, no solo reconocer la respuesta correcta en un test | Deseable | Hay **un mini reto por módulo, obligatorio**: el módulo no se completa en la montaña hasta aprobarlo (nota ≥ 5), aunque sea opcional en mi itinerario. Puedo repetirlo. Recibo una nota y un comentario; la corrección puede tardar unos segundos y la pantalla lo indica (decisión del 30/11: como el reto es obligatorio, mejor esperar a la IA que quedarse sin corregir). La corrección se basa solo en el contenido de la sección y en mi respuesta. Mi respuesta pasa por el filtro de datos personales antes de llegar a la IA. Máximo 50 mini retos al mes. Mis intentos se guardan. |
| **HU10** | Alumno | Hacer un test final del curso al completar todos los módulos | Demostrar que he aprendido el curso entero antes de llegar a la cima | Deseable | Se desbloquea al completar los 4 módulos (con sus retos). Una pregunta tipo test por vídeo, elegida al azar entre las del test previo, corregida en el servidor con código y sin IA. Apruebo con el 70 % (9 de 12). Si suspendo, lo repito con otras preguntas y no veo las soluciones. Mientras lo hago, el profesor IA no responde. Al aprobarlo, mi montañista llega a la cima y gano la insignia. |

5\. Arquitectura

![Diagrama de arquitectura](docs/arquitectura.png)

### Resumen

Aplicación web progresiva (PWA) servida desde un servidor cloud con tres contenedores Docker (nginx, backend FastAPI y PostgreSQL), conectada a un único proveedor de IA externo: Scaleway Generative APIs, con servidores en París (UE).

### Piezas

| Pieza | Tecnología | Qué hace |
| :---- | :---- | :---- |
| Móvil del alumno | Navegador del móvil, PWA instalable | Interfaz mobile-first usable con una mano. Guarda en el móvil las tarjetas del Modo 4G para usarlas sin conexión. |
| Servidor web | nginx (contenedor) | Sirve los ficheros de la PWA y redirige las peticiones `/api` al backend. Gestiona HTTPS. |
| Backend | Python \+ FastAPI (contenedor) | Lógica de la aplicación: login, itinerarios, tests, progreso y puntos. Es la única pieza que habla con la IA: aplica el filtro de datos personales, controla el cupo de cada alumno y guarda la API key. |
| Base de datos | PostgreSQL (contenedor) | Guarda alumnos, perfiles, itinerarios, intentos, consultas y telemetría. Los datos personales nunca salen de aquí. |
| Catálogo | `catalogo.json` | Curso, módulos, vídeos, fragmentos, preguntas, resúmenes y tarjetas. Las preguntas, los tests previos, las tarjetas y los mini retos los escribe a mano el creador del curso (`datos/contenido/`); los cortes y los resúmenes salen del Recortador. Se carga a mano, sin panel de administración. |
| Proceso offline | Script Python | Se ejecuta una vez por vídeo: Transcriptor (Whisper large-v3) y Recortador (DeepSeek V4 Flash). Genera los fragmentos y los resúmenes de `catalogo.json`. |
| Proveedor de IA | Scaleway Generative APIs (París, UE) | Ejecuta los agentes con DeepSeek V4 Flash, un modelo abierto que Scaleway aloja en sus propios servidores: Selector de cursos, Profesor particular, Examinador y Analizador de datos. |
| Vídeos | Reproductor de vídeo HTML5 en la PWA. Los vídeos se sirven como ficheros desde nuestro servidor (nginx); en producción, desde el almacenamiento de 480 Academy. | Reproduce los vídeos del catálogo dentro de la propia plataforma y los pausa en los puntos que marca el Recortador para mostrar las preguntas. |

### Recorrido de los datos del alumno

1. El alumno usa la PWA en su móvil, que se comunica con el servidor por HTTPS.  
2. nginx pasa la petición al backend FastAPI.  
3. El backend guarda los datos del alumno en PostgreSQL.  
4. Cuando hace falta la IA, el backend quita los datos personales, sustituye la identidad por un ID aleatorio y llama a la IA (Scaleway).  
5. La respuesta de la IA vuelve al backend, que la guarda y la envía al móvil.

El móvil nunca llama directamente a la IA, y la IA nunca recibe nombres, emails ni datos identificables.

### Pensado para integrarse después

El backend expone una API REST documentada automáticamente por FastAPI (OpenAPI). Cuando la plataforma de 480 Academy tenga API, el login, el catálogo y el progreso se pueden conectar a ella sin cambiar la PWA ni los agentes.

## 6\. Modelo de datos y flujo de IA

### Entidades principales (PostgreSQL, en nuestro servidor)

| Entidad | Datos que guarda | ¿Sale hacia la IA? |
| :---- | :---- | :---- |
| Alumno | ID aleatorio (UUID), nombre, apellidos, email, contraseña cifrada, menor de edad (sí/no) | No, nunca |
| Perfil | Nivel, intereses, objetivo, disponibilidad y si hace el curso por su empresa (sí/no). Respuestas del formulario inicial | Sí, sin ID ni alias |
| Catálogo | Curso, módulos, vídeos, fragmentos y transcripciones (`catalogo.json`) | Sí, no es dato personal |
| Itinerario | Lista ordenada de módulos y fragmentos recomendados para cada alumno | No, lo genera la IA y se guarda en nuestra base de datos |
| Intento | Respuestas a preguntas, tests y mini retos, con nota y fecha | Sí, solo el texto de la respuesta, filtrado |
| Consulta | Dudas enviadas al Profesor particular y sus respuestas | Sí, solo el texto de la duda, filtrado |
| Telemetría | Eventos de vídeo: play, pausa, salto, fragmento completado | Sí, agregada y con el ID aleatorio |
| Ficha tutor | Resumen semanal y alertas por alumno | No, se asocia al alumno solo en nuestro servidor |
| Recompensas y personaje | Insignias conseguidas, objetos desbloqueados y objetos equipados en el personaje | No, nunca |
| Inscripción | Alumno, curso inscrito, fecha de inscripción y estado de la inscripción | No, se gestiona en nuestro servidor |
| Progreso | Fragmentos y módulos completados, porcentaje de avance, puntos y checkpoints alcanzados | Sí, solo datos de aprendizaje necesarios para el análisis, sin datos identificativos directos |

Qué datos salen hacia cada agente

| Agente | Qué recibe | Datos personales |
| :---- | :---- | :---- |
| Transcriptor y Recortador | Audio y transcripción de los vídeos del catálogo | Ninguno |
| Selector de cursos | Nivel, intereses, objetivo y mapa del curso | Ninguno (sin ID ni alias) |
| Profesor particular | Texto de la duda, fragmento actual y nivel | Ninguno tras el filtro |
| Examinador | Respuesta al reto y contenido del fragmento | Ninguno tras el filtro |
| Analizador de datos | Telemetría y notas con ID aleatorio | Pseudonimizados |

### Cómo cumplimos la condición de privacidad

- **Minimización:** los datos de registro (nombre, apellidos, email) solo se usan para identificar al alumno en la plataforma y se quedan en nuestra base de datos. El formulario inicial no vuelve a pedirlos: solo pregunta lo necesario para personalizar (nivel, intereses y objetivo).

- **Pseudonimización:** la IA solo ve un ID aleatorio. La relación entre ese ID y el alumno real solo existe en nuestra base de datos.

- **Filtro de datos personales:** antes de enviar cualquier texto escrito por el alumno (dudas, retos), el backend lo pasa por un filtro en tres pasos, que se ejecuta en nuestro servidor, sin red:

  1. Expresiones regulares para formatos fijos: emails, teléfonos, DNI/NIE, IBAN, tarjetas, perfiles de redes sociales y matrículas.  
  2. Reglas de contexto («me llamo…», «soy de…», «vivo en la calle…», «tengo 15 años», «estudio en el instituto…») y un diccionario de nombres propios frecuentes.  
  3. Un pequeño modelo de IA en local, spaCy `es_core_news_md` (unos 40 MB), que detecta los nombres de personas y lugares que las reglas no conocen.

  Lo detectado se sustituye por `[DATO]` antes de llamar a la IA. Ningún filtro automático es perfecto, por eso se combina con las demás medidas: la IA nunca recibe el nombre ni el email del alumno y solo ve un ID aleatorio.

- **Proveedor europeo:** Scaleway, empresa francesa con servidores en París: los datos no salen de la UE. El modelo es abierto y lo ejecuta Scaleway en su infraestructura, así que los textos no llegan al fabricante del modelo. Antes de producción hay que confirmar en el contrato de tratamiento de datos (DPA) que Scaleway no conserva los textos ni los usa para entrenar.

- **La clave de la API solo está en el backend:** el móvil nunca llama directamente a la IA.

- **Menores:** si el alumno tiene menos de 14 años, se requiere el consentimiento del padre, madre o tutor legal al registrarse (LOPDGDD, art. 7).

- **Conservación limitada:** las consultas y respuestas libres se borran a los 90 días, y el alumno puede pedir la eliminación de todos sus datos.

## 7\. Agentes de IA

| Agente | Qué hace | Modelo y por qué | Entrada | Salida | Límites |
| :---- | :---- | :---- | :---- | :---- | :---- |
| Transcriptor (Offline) | Transcribe los vídeos a texto para nuestra BBDD | Whisper large-v3 en Scaleway (0,003 €/min) | Archivo de audio o enlace del vídeo del catálogo | Transcripción en texto plano con marcas de tiempo | 1 ejecución por vídeo |
| Recortador de vídeo (Offline) | Divide los vídeos en fragmentos (marca dónde se pausa el vídeo para preguntar) y escribe el título y el resumen de cada fragmento y de cada vídeo. No escribe las preguntas, los tests ni las tarjetas: los hace a mano el creador del curso | DeepSeek V4 Flash, con razonamiento alto: se ejecuta una vez por vídeo y sus cortes se notan en todo el curso | Transcripción completa con timestamps del Transcriptor | JSON con fragmentos, resúmenes, conceptos y nivel (se guarda en `catalogo.json`) | 1 ejecución por vídeo |
| Selector de cursos personalizado | Selecciona los módulos y subsecciones más relevantes según las respuestas del alumno y sus aptitudes | DeepSeek V4 Flash, sin razonamiento: tiene que responder en menos de 10 s | Respuestas del formulario inicial, nivel/aptitudes y mapa de subsecciones del curso | JSON con itinerario personalizado | Los 135 perfiles posibles se precalculan y revisan por versión del curso; en vivo, solo de respaldo. No genera contenido, solo filtra |
| Profesor particular | Resuelve dudas rápidas del alumno en español con el contexto de la subsección que acaba de ver | DeepSeek V4 Flash, sin razonamiento: tiene que responder en menos de 10 s | Duda del alumno, curso activo, subsección, nivel del alumno | Explicación breve | Máximo 100 consultas al mes por alumno. Solo resuelve dudas sobre los vídeos, no durante los exámenes (lo sabe el servidor). Avisa a un tutor humano al momento si hay señales de riesgo. |
| Examinador | Corrige la respuesta del alumno a los mini retos abiertos que escribe el creador del curso | DeepSeek V4 Flash, con razonamiento bajo: tiene que comprobar código y responder en menos de 10 s | Subsección actual \+ enunciado del mini reto \+ respuesta del alumno | Nota y feedback | Máximo 50 mini retos al mes por alumno. Evalúa solo en base al contenido de la sección y la respuesta. Cada criterio cumplido lleva una cita literal de la respuesta, que el código comprueba; la nota la calcula el código. |
| Analizador de datos | Analiza la telemetría del usuario (vídeos vistos, pausas, aciertos) y sus preguntas para ofrecer un resumen personalizado al tutor. En el mismo informe dice qué fragmentos del curso cuestan más y propone FAQ en borrador para el creador | DeepSeek V4 Flash, con razonamiento alto: va en lote y el tiempo de respuesta no importa | Telemetría, notas y dudas filtradas, con ID aleatorio (pseudonimizadas) | Ficha resumen para los tutores, resumen del grupo y prioridades, y fragmentos que cuestan con FAQ en borrador | Analiza a posteriori, por lotes; una llamada más une los lotes en un resumen del grupo y otra analiza el contenido (datos por fragmento, sin nada por alumno). Las FAQ solo se publican si el creador las aprueba |

## 8\. Contenido

### Curso elegido

**Introducción a Python.** Es un curso de formación tecnológica como los del catálogo de 480 Academy y reproduce su problema real: alumnos con niveles muy distintos (desde quien nunca ha programado hasta quien ya conoce otro lenguaje), lo que permite demostrar la personalización del itinerario.

### Vídeos (12 vídeos de YouTube en español, 13-25 minutos)

Curso de origen: *"Curso Python desde 0"*, canal Píldoras Informáticas.

Para el prototipo, los vídeos se descargan y se sirven desde nuestro servidor, igual que funcionaría con el catálogo propio de 480 Academy. Los enlaces de la tabla indican el origen de cada vídeo.

| Módulo | Nº | Vídeo | Enlace | Duración | Transcripción |
| :---- | :---- | :---- | :---- | :---- | :---- |
| 1\. Primeros pasos | 1 | Introducción (Vídeo 2\) | [https\://www\.youtube.com/watch?v=9ojhJsXNWCI](https://www.youtube.com/watch?v=9ojhJsXNWCI) | 15:03 | Subtítulos de YouTube |
| 1\. Primeros pasos | 2 | Sintaxis básica I (Vídeo 3\) | [https\://www\.youtube.com/watch?v=yppT6GPZMyo](https://www.youtube.com/watch?v=yppT6GPZMyo) | 13:23 | Generada con Whisper |
| 1\. Primeros pasos | 3 | Tipos, operadores y variables (Vídeo 4\) | [https\://www\.youtube.com/watch?v=u4I9PqhqCo8](https://www.youtube.com/watch?v=u4I9PqhqCo8) | 21:27 | Generada con Whisper |
| 2\. Control de flujo | 4 | Condicionales I (Vídeo 10\) | [https\://www\.youtube.com/watch?v=iV-4F0jGWak](https://www.youtube.com/watch?v=iV-4F0jGWak) | 22:57 | Subtítulos de YouTube |
| 2\. Control de flujo | 5 | Condicionales II (Vídeo 11\) | [https\://www\.youtube.com/watch?v=cf7o4s9nFu8](https://www.youtube.com/watch?v=cf7o4s9nFu8) | 20:47 | Generada con Whisper |
| 2\. Control de flujo | 6 | Bucles I: For (Vídeo 14\) | [https\://www\.youtube.com/watch?v=GQGhU1526Oo](https://www.youtube.com/watch?v=GQGhU1526Oo) | 18:18 | Generada con Whisper |
| 3\. Estructuras de datos | 7 | Las listas (Vídeo 7\) | [https\://www\.youtube.com/watch?v=Q8hugySbLQQ](https://www.youtube.com/watch?v=Q8hugySbLQQ) | 24:35 | Subtítulos de YouTube |
| 3\. Estructuras de datos | 8 | Las tuplas (Vídeo 8\) | [https\://www\.youtube.com/watch?v=Ufqh8aoR9hE](https://www.youtube.com/watch?v=Ufqh8aoR9hE) | 18:41 | Generada con Whisper |
| 3\. Estructuras de datos | 9 | Los diccionarios (Vídeo 9\) | [https\://www\.youtube.com/watch?v=2OmgHl8lp0I](https://www.youtube.com/watch?v=2OmgHl8lp0I) | 21:11 | Generada con Whisper |
| 4\. Funciones y ficheros | 10 | Funciones I (Vídeo 5\) | [https\://www\.youtube.com/watch?v=VY448UWAQ\_0](https://www.youtube.com/watch?v=VY448UWAQ_0) | 18:26 | Subtítulos de YouTube |
| 4\. Funciones y ficheros | 11 | Funciones II (Vídeo 6\) | [https\://www\.youtube.com/watch?v=vawEHhV\_HFA](https://www.youtube.com/watch?v=vawEHhV_HFA) | 16:34 | Generada con Whisper |
| 4\. Funciones y ficheros | 12 | Archivos externos I (Vídeo 37\) | [https\://www\.youtube.com/watch?v=V87m9SltcI8](https://www.youtube.com/watch?v=V87m9SltcI8) | 15:36 | Generada con Whisper |

### De dónde salen el texto y las transcripciones

Reproducimos la situación real de 480 Academy: solo un 30 % del catálogo tiene transcripción. En nuestra muestra, 4 de los 12 vídeos (33 %) usan los subtítulos existentes de YouTube, revisados a mano.

Los 8 vídeos restantes se transcriben con el agente Transcriptor, que genera texto con marcas de tiempo. En el prototipo, 7 se transcribieron en local con Whisper large-v3-turbo (gratis) y 1 con Whisper large-v3 en Scaleway; en producción irían todos por Scaleway. Es un proceso offline que se ejecuta una sola vez por vídeo. Los vídeos de la muestra son de un curso público de YouTube (Píldoras Informáticas), citado en `datos/videos.json`.

Todas las transcripciones pasan por el agente Recortador, que divide cada vídeo en fragmentos y marca dónde van las preguntas. El resultado se guarda en `catalogo.json`.

A partir de esos fragmentos, el creador del curso escribe a mano las preguntas tipo test, el test previo, las tarjetas del Modo 4G y los mini retos de cada vídeo (`datos/contenido/<vídeo>.json`): la IA no genera contenido evaluable. Los cortes y los resúmenes que propone el Recortador los revisa el equipo antes de publicarlos. Para el prototipo, el equipo ha escrito un contenido de ejemplo para los 12 vídeos.

El catálogo se carga a mano mediante `catalogo.json`, sin panel de administración, tal como pide el cliente.

## 9\. Coste

Precios de pago por uso de Scaleway (región París), en euros, consultados el 27 de noviembre de 2026: DeepSeek V4 Flash cuesta 0,40 € por millón de tokens de entrada (0,08 € si están en caché) y 0,80 € por millón de salida; Whisper large-v3, 0,003 € por minuto de audio. Los tokens por llamada son los medidos con la IA real en la evaluación del 28/11 (`evals/resultados-deepseek-v4-flash-0731.md`, 28/28 superadas) y, para el Recortador, al procesar los 12 vídeos del prototipo. Es la única fuente de estas cifras: los demás documentos remiten aquí.

### Coste único (procesar el catálogo)

| Tarea | Hipótesis | Coste |
| :---- | :---- | :---- |
| Transcriptor (Whisper large-v3, 0,003 €/min) | 280 vídeos sin transcripción (70 % de 400\) × 15 min \= 4.200 min | 12,60 € |
| Recortador (DeepSeek V4 Flash, razonamiento alto) | 400 vídeos × menos de 0,015 € (con preguntas y tarjetas costó 0,015 € por vídeo en el prototipo; solo con cortes y resúmenes la salida es más corta, pendiente de medir) | < 6 € |
| Itinerarios precalculados (Selector) | 135 perfiles × ~0,0011 €, por versión del curso | ≈ 0,15 € |
| **Total** |  | **< 18,75 €, una sola vez** |

### Coste mensual por alumno (peor caso: todos agotan su cupo)

| Agente | Modelo | Uso al mes | Tokens por llamada (entrada / salida) | Por alumno | 1.200 alumnos |
| :---- | :---- | :---- | :---- | :---- | :---- |
| Selector de cursos | DeepSeek V4 Flash | Precalculado (coste único). En vivo solo de respaldo | 2.190 / 290 | 0 € | 0 € |
| Profesor particular | DeepSeek V4 Flash | 100 dudas | 2.550 / 145 | 0,114 € | 136 € |
| Examinador | DeepSeek V4 Flash | 50 mini retos | 1.220 / 565 | 0,047 € | 56 € |
| Analizador de datos | DeepSeek V4 Flash | 4 informes (1 por semana), en lotes de varios alumnos, + 1 resumen del grupo y 1 análisis del contenido por informe | ≈ 630 / 800 por alumno | 0,0036 € | 4,30 € |
| **Total** |  |  |  | **≈ 0,16 €** | **≈ 197 €/mes** |

Con un uso típico (30 dudas y 15 mini retos al mes), el coste baja a unos **0,05 € por alumno y mes**. Con DeepSeek V4.1 Flash, que sacó la misma nota en la evaluación, serían 0,25 € y 294 €/mes: por eso usamos V4 Flash (`docs/decisiones.md`, punto 2).

### Cómo lo reduciríamos

- **Caché de prompts en el Profesor y el Examinador:** las instrucciones y el contexto del curso se repiten en cada llamada, y Scaleway cobra los tokens de entrada en caché un 80 % más baratos (0,08 € frente a 0,40 €). En el Profesor, la entrada supone casi el 90 % del coste, así que es el ahorro más directo.  
- **Sin razonamiento donde no hace falta:** el Selector y el Profesor no razonan, así que no pagan tokens de razonamiento y responden en pocos segundos. Solo razonan el Examinador (poco), el Analizador y el Recortador.  
- **Lotes para el Analizador y el Recortador:** no necesitan respuesta inmediata, así que pueden ir por el procesamiento por lotes de Scaleway, con un 50 % de descuento (condiciones pendientes de confirmar).  
- **Procesamiento previo del contenido:** el Transcriptor y el Recortador procesan los vídeos una sola vez. Los resultados se reutilizan sin generar nuevas peticiones por cada alumno.  
- **Respuestas cortas:** el Selector solo explica los módulos y los vídeos opcionales (salida por excepciones), y el Profesor responde en menos de 120 palabras.  
- **Itinerarios precalculados:** el formulario tiene preguntas cerradas, así que solo hay 135 perfiles posibles para la IA. Se calculan una vez por versión del curso (`scripts/precalcular_itinerarios.py`), el equipo los revisa y el alumno recibe el suyo al instante y sin coste.
- **Lo repetido no se paga:** la misma respuesta al mismo mini reto recibe la misma corrección desde la caché, «gracias» u «ok» se responden sin IA y las FAQ aprobadas por el creador resuelven las dudas más comunes antes de abrir el Profesor.  
- **Cupos por alumno:** los límites de 100 dudas y 50 mini retos ya fijan un techo de gasto conocido. Además, el código tiene un plan B sin IA para cada agente.

## 10\. Ideas originales

Transformar la plataforma actual en un entorno personalizado y medible con mentalidad *mobile-first*, dando tiempo a los tutores para realizar mentorías personalizadas y con mayor valor a los alumnos. Nuestra plataforma ofrece un entorno visual con recompensas y checkpoints en el que los alumnos ven su progreso y están motivados a mejorar. Integramos 6 agentes de IA que cubren el ciclo y sirven de apoyo al alumno en su ciclo completo:

- Personalización desde el principio.  
- Acompañamiento real y validación instantánea, ofreciendo retos abiertos y soluciones.  
- Visibilidad real y análisis de datos, liberando a los tutores y entregando soluciones.

### Idea 1: Modo 4G (repaso en 5 minutos)

- **Qué es:** un modo de estudio para los ratos muertos (el autobús, una pausa en el trabajo, una cola), cuando el alumno no puede ver un vídeo de 20 minutos con sonido o no tiene buena cobertura. En lugar del vídeo, la app muestra tarjetas de repaso que se pasan con una mano, cada una con un concepto clave del fragmento y una pregunta rápida.  
- **Cómo funciona:**  
  - Las tarjetas las escribe el creador del curso junto con el resto del contenido de cada vídeo. No hay llamadas a la IA por alumno, así que el coste mensual no aumenta.  
  - La PWA descarga en segundo plano las tarjetas de los próximos módulos del itinerario del alumno, para que funcionen aunque se pierda la cobertura.  
  - En producción, las tarjetas que el alumno falla volverían a aparecer en días posteriores (repaso espaciado), y las respuestas se sincronizarían con el servidor al recuperar la conexión. En el prototipo solo implementamos la consulta sin conexión.  
- **Por qué mejora la experiencia del alumno:**  
  - El 71 % del tráfico de 480 Academy llega desde el móvil, pero los vídeos largos están pensados para verse con tiempo. El Modo 4G usa el móvil para lo que se usa de verdad: sesiones cortas.  
  - Si el alumno no puede ver el vídeo en ese momento, al menos repasa lo esencial en lugar de saltárselo.  
  - El repaso espaciado mejora la memoria a largo plazo y prepara mejor el examen final.  
- **Por qué mejora el trabajo de los tutores:**  
  - Los resultados de las tarjetas llegan al Analizador de datos, así los tutores saben qué conceptos fallan más alumnos y pueden centrar ahí sus mentorías.

### Idea 2: La montaña y el personaje

- **Qué es:** cada curso es una montaña y cada módulo es una parada del camino. El alumno tiene un personaje propio que sube la montaña a medida que avanza. Al completar módulos desbloquea objetos para personalizarlo (botas, camisetas, gorros) y al llegar a la cima gana la insignia del curso.

  Además, al llegar a la cima el alumno obtiene un certificado visual con su personaje equipado, que puede descargar o compartir en LinkedIn. Hoy 480 Academy no ofrece certificado: para el alumno es un logro que puede enseñar, y para la academia, publicidad gratuita en cada publicación. El certificado se genera en el móvil del alumno, sin IA; el nombre es opcional y los menores de edad no ven la opción de LinkedIn.

- **Por qué mejora la experiencia del alumno:**

  - El progreso deja de ser un porcentaje abstracto: el alumno ve dónde está y cuánto le falta.  
  - Cada módulo da una recompensa visible, y eso da un motivo para no saltarse módulos ni vídeos.  
  - El personaje es suyo y lo personaliza con lo que ha ganado aprendiendo, no comprando, lo que refuerza su vínculo con la plataforma.  
- **Por qué mejora el trabajo de los tutores:**

  - La posición de cada alumno en la montaña permite ver de un vistazo quién avanza y quién se ha quedado parado.

### Hacia dónde podría crecer: el contenido que aprende de sus alumnos

Las dudas al Profesor IA, los fallos en las preguntas y los saltos del vídeo se guardan asociados a cada fragmento. Con ellos, el **Analizador de datos** avisa cada semana de qué partes de los vídeos no se entienden bien y propone FAQ en borrador al creador. Así 480 Academy sabe qué contenido mejorar con datos reales y no con intuiciones, por unos céntimos al mes y sin datos personales, porque el análisis es por fragmento y no por alumno. Las FAQ que aprueba el creador aparecen antes de abrir el Profesor: el curso resuelve solo las dudas más comunes.

## 11\. Alcance

### Qué entra

- **HU1.** Registro y formulario inicial con nivel, intereses y objetivo.  
- **HU2.** Itinerario personalizado generado por el Selector de cursos.  
- **HU3.** Vídeos divididos en fragmentos con preguntas tipo test entre ellos.  
- **HU4.** Ver el resumen del vídeo y hacer el test directamente para saltarlo.  
- **HU5.** Profesor particular IA para resolver dudas sobre el fragmento actual.  
- **HU6.** Progreso en forma de montaña con el personaje del alumno, insignia al llegar a la cima y objetos desbloqueables por módulo (versión básica: un personaje con 3-4 objetos).  
- Catálogo de 12 vídeos de un único curso (Introducción a Python), procesado previamente con el Transcriptor y el Recortador y cargado en `catalogo.json`.  
- Filtro básico de datos personales antes de enviar texto a la IA.  
- Despliegue con Docker Compose (nginx, FastAPI y PostgreSQL) accesible desde el móvil para la demo.

### Qué entra si da tiempo

- **HU7.** Modo 4G en versión básica: tarjetas de repaso escritas por el creador del curso y guardadas en el móvil con la PWA.  
- **HU8.** Ficha resumen para tutores generada por el Analizador de datos.  
- **HU9.** Mini retos abiertos corregidos por la IA (agente Examinador).  
- Certificado del curso con el personaje en la cima, descargable y compartible en LinkedIn (especificado en `CERTIFICADO.md`).

### Qué queda fuera

- Registro completo: recuperación de contraseña y consentimiento parental real para menores.  
- Repaso espaciado y sincronización sin conexión del Modo 4G.  
- Tienda o catálogo amplio de objetos para el personaje y animaciones elaboradas.  
- Integración con la plataforma actual de 480 Academy, que no tiene API pública.  
- Panel de administración y subida de vídeos, que el cliente no quiere.  
- Despliegue en producción, alta disponibilidad y escalado para 1.200 alumnos.  
- Informe semanal de fragmentos problemáticos para el equipo de contenidos (se describe en el apartado 10 como línea futura).

### Por qué

Tenemos una sesión de 4 horas más la semana opcional. Priorizamos una demo de punta a punta desde el móvil que muestre el recorrido completo del alumno: registro, itinerario personalizado, vídeo con preguntas, dudas con el profesor IA y su personaje subiendo la montaña. Esto cubre los cuatro problemas del cliente y nuestra idea original. Lo que queda fuera no aporta a esa demo o depende de sistemas del cliente a los que no tenemos acceso, pero la arquitectura está pensada para añadirlo después.
# Registro del harness

Hemos programado con **Claude Code** como asistente. Aquí apuntamos los fallos que importaban, tanto suyos como de los agentes de IA del producto, y lo que hicimos para que no se repitan: casi siempre un test o una regla en el código, no una nota.

| Fecha | Fallo | Qué lo evita ahora |
|---|---|---|
| 26/11 | `/api/catalogo` enviaba al móvil las soluciones de los mini retos | El catálogo público las quita; `test_el_catalogo_publico_no_lleva_soluciones` |
| 26/11 | Las reglas de privacidad de `AGENTS.md` estaban solo escritas | `tests/ia/test_arquitectura.py`: una única salida hacia la IA y un ID «canario» que comprueba que ni el id ni los datos del alumno llegan a ningún agente |
| 26/11 | Nada impedía subir una clave al repositorio | `.gitignore` y detector de secretos en `scripts/verificar.py` |
| 26/11 | El Examinador suspendía la solución de referencia por «copiada» | Prompt: no juzga la originalidad, cada criterio por separado; caso en `evaluar_agentes.py` |
| 26/11 | Un alumno que quería dejar el curso no llegaba al tutor | Las señales de riesgo avisan al tutor diga lo que diga la IA (`privacidad.senales_de_riesgo`) |
| 27/11 | spaCy tomaba «Gracias» por un nombre y dejaba pasar «Soy Kevin» | Palabras corrientes que no se tapan y reglas de contexto; tests del filtro |
| 27/11 | El asistente lanzó pruebas de pago con la IA real sin avisar | Regla del equipo: sin preguntar, solo pruebas de menos de 5 céntimos y siempre se informa del gasto |
| 27/11 | Los endpoints de IA aceptaban el id del alumno en la petición: se podía gastar el cupo de otro | El alumno sale de la sesión; `test_el_alumno_sale_de_la_sesion_no_del_cuerpo` |
| 27/11 | Un test podía hacer llamadas de pago con la clave del portátil | Los tests quitan siempre la clave y van en modo simulado |
| 27/11 | Docker y el entorno local podían instalar versiones distintas | Las mismas versiones fijadas en los dos; `test_docker_y_uv_instalan_las_mismas_versiones` |
| 27/11 | El Recortador escribía las preguntas y los retos, que son del creador del curso | Solo corta y resume; el contenido va en `datos/contenido/` y se valida |
| 28/11 | `nota = 10` en el código de un alumno se tomaba por «ponme un 10» | La manipulación solo se busca en la prosa; el Examinador tiene que citar la respuesta y el código comprueba la cita |
| 28/11 | El filtro de privacidad rompía el código del alumno | En el código solo se filtran los comentarios y los textos entre comillas |
| 28/11 | El historial del Profesor y el estado de examen los mandaba el móvil | Los guarda el servidor (`ia_consulta`, `ia_evaluacion`) |
| 28/11 | Dos peticiones a la vez pasaban el control de cupo | Reserva atómica en una sola sentencia; probado con 20 a la vez |
| 28/11 | El Profesor podía tardar más de 80 s si el proveedor fallaba | Plazo total por agente (8-9 s en los del alumno) y cortacircuitos |
| 28/11 | En la demo real, «Ejemplo:» se tapaba como nombre y el Examinador veía un error de sintaxis que no existía | Palabras del curso que no se tapan y solo se comprueban las líneas de código; test con ese caso |

# Sistema de diseño de 480 Academy

Guía para trasladar el lenguaje visual de **Learnby-do / Cuatroochenta** a una PWA educativa. Las dos capturas entregadas el 28/11/2026 son la referencia visual principal. La primera muestra la cabecera y el hero de Learnby-do (1917 × 870 px); la segunda, la sección «¿Por qué en Learnby-do?» (1917 × 885 px). No se incorporan al repositorio: antes de guardar capturas, logos, fotografías o fuentes de terceros hay que comprobar la autorización de uso.

`SPEC.md`, `docs/MONTANA.md` y `docs/CERTIFICADO.md` fijan el comportamiento de aprendizaje, montaña y certificado. Esta guía define la presentación; no añade funcionalidades. Las pantallas actuales de HU1/HU2 todavía no se han adaptado a esta revisión.

## 1. Evidencia y grado de certeza

| Rasgo | Evidencia | Certeza y límite |
| --- | --- | --- |
| Cabecera en dos franjas oscuras; logotipo 480, navegación blanca y acción coral | Visible en ambas capturas | **Observado** en escritorio. No trasladar la navegación corporativa completa al móvil. |
| Hero fotográfico en blanco y negro, oscurecido, con grandes planos diagonales coral y título blanco/coral | Primera captura | **Observado**. Los tamaños de CSS y la técnica del tratamiento no están verificados. |
| Sección clara con titular negro, mucho espacio vacío, fotografía monocroma junto a fotografía en color y grandes cheurones gris pálido | Segunda captura | **Observado**. No se conoce la procedencia ni licencia de las fotos. |
| Coral `#FF4950`, cian `#1CF9FC`, verde `#39FE90`, fondo claro `#F7F7F7` | Píxeles de zonas planas de las capturas, muestreados localmente | **Confirmado en estos archivos PNG**, no confirmado como token oficial de la web. La compresión, escala y captura pueden alterar otros píxeles. |
| Grafito `#1F2222`, gris de cabecera `#3F4242`, blanco `#FFFFFF` | Muestras de las capturas y valores ya documentados | **Confirmado en puntos de la captura**; su papel como token de diseño es una decisión de esta guía. |
| Fuente «LL Circular» en la web y DM Sans como sustituta | Afirmación de la versión anterior de este documento; DM Sans ya se carga en el frontend | **No verificado de forma independiente** en las capturas. Mantener DM Sans como fuente disponible del prototipo hasta confirmar licencia y familia oficial. |
| Medidas y disposición en móvil y tablet | Las referencias aportadas solo muestran escritorio | **Adaptación estimada** para la PWA; validar con capturas reales de la aplicación. |

Los valores siguientes son **tokens de implementación propuestos**, no una afirmación de que el CSS corporativo tenga esos valores exactos. Si una nueva evidencia oficial los contradice, registrar el cambio y actualizar esta guía antes de extenderlo a pantallas.

**Proporciones estimadas en los PNG de escritorio:** la franja superior ocupa unos `60–67 px` y la navegación principal unos `100–135 px`; el contenido empieza a unos `84 px` del borde izquierdo. El título del hero ocupa dos líneas enormes en el tercio izquierdo, mientras la foto llena todo el fondo. En la sección clara, el título queda arriba y las dos fotografías rectangulares de aproximadamente `720 px` de ancho se separan unos `168 px`, con un vacío vertical amplio entre título e imágenes. La acción cian visible mide alrededor de `50 px` de alto y tiene extremos redondos; la acción coral de la cabecera es rectangular. Son distancias **medidas sobre la imagen**, no píxeles CSS ni instrucciones para copiar la portada.

## 2. Principios de composición

1. **Contraste de secciones:** abrir con una superficie oscura y alternar con superficies claras para contenido de lectura. La referencia no justifica un modo oscuro uniforme para toda la app. La montaña de `docs/MONTANA.md` conserva su fondo oscuro específico.
2. **Titulares con protagonismo:** pocas palabras, peso alto, interlineado compacto y alineación izquierda. No convertir cada tarjeta en un pequeño hero.
3. **Color con función:** coral para acento de marca y acciones muy destacadas; cian para acciones de aprendizaje y foco; verde para progreso, aciertos y recompensas. El error necesita texto/icono además del color.
4. **Imágenes editoriales:** fotografías grandes y recortes contundentes. La combinación monocromo/color pertenece a una misma sección, no a todas las imágenes por sistema.
5. **Geometría contenida:** planos diagonales coral y cheurones gris pálido pueden enmarcar contenido. Se hacen con CSS/SVG propio y nunca deben tapar texto o controles.
6. **Interfaz educativa:** conservar el orden y las acciones de cursos, itinerarios, vídeos y actividades de `SPEC.md`. No copiar el menú de la portada, sus redes sociales ni su CTA comercial.

## 3. Tokens de color

| Token semántico | Valor propuesto | Aplicación |
| --- | --- | --- |
| `--ink` | `#1F2222` | Texto sobre claro; texto sobre cian, verde o coral; fondo oscuro profundo. |
| `--header` | `#3F4242` | Segunda franja de cabecera o superficie oscura media. |
| `--surface-dark` | `#2A2E2E` | Panel oscuro de actividad o montaña, ya usado en el prototipo. |
| `--paper` | `#F7F7F7` | Lienzo claro principal. |
| `--white` | `#FFFFFF` | Texto sobre oscuro y paneles claros destacados. |
| `--muted-dark` | `#D0D5D2` | Texto secundario sobre oscuro. |
| `--muted-light` | `#4D4D4D` | Texto secundario sobre claro. |
| `--coral` | `#FF4950` | Banda, plano geométrico, énfasis de marca y CTA especial. |
| `--cyan` | `#1CF9FC` | Acción principal de estudio, enlace/foco sobre oscuro. |
| `--green` | `#39FE90` | Avance, respuesta correcta, logro y estados positivos. |
| `--chevron` | `#E8E8E8` | Decoración de bajo contraste en fondos claros; **estimado** de la captura. |

Los tres acentos saturados se muestrearon en áreas planas: coral en la franja «Contacto», cian en «Solicitar prácticas» y verde en el control de accesibilidad. El fondo claro se muestreó en la segunda captura. No tomar muestras de fotografía, sombras ni bordes suavizados como colores de marca.

**Contraste medido con WCAG 2.1:** cian/`--ink` ≈ 12,2:1; verde/`--ink` ≈ 12,0:1; coral/`--ink` ≈ 4,8:1; blanco/`--ink` ≈ 16,0:1. Coral/blanco ≈ 3,3:1, suficiente solo para texto grande, por lo que los botones pequeños coral de la app llevan texto oscuro. Cian y verde como texto sobre `--paper` no alcanzan contraste de lectura: usarlos como fondo, borde o icono acompañado de texto oscuro. Comprobar siempre los estados reales, incluidas fotos y transparencias.

No asignar al coral el significado exclusivo de error: en la referencia es un acento de marca. En errores, combinar mensaje explícito, icono y borde; no depender solo del tono.

## 4. Tipografía

La referencia presenta una sans geométrica de formas redondeadas, titulares muy pesados y navegación en negrita. La familia exacta **no se puede identificar solo por la captura**. La documentación anterior atribuía «LL Circular» a la web, pero no incluye prueba ni licencia disponible. El frontend ya usa **DM Sans**; se mantiene como sustituta operativa, no como equivalencia exacta. No descargar ni incorporar fuentes comerciales sin licencia.

```css
font-family: "DM Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
```

| Rol | Móvil (valor de app) | Tablet | Escritorio | Uso |
| --- | --- | --- | --- | --- |
| Título de pantalla | 32/36 px, 700 | 40/44 px, 700 | 52/56 px, 700 | Una idea por línea; evitar títulos enteros en mayúsculas. |
| Título de sección | 24/29 px, 700 | 30/36 px, 700 | 38/44 px, 700 | Alternancia de secciones claras y oscuras. |
| Título de tarjeta/módulo | 20/25 px, 700 | 22/28 px, 700 | 24/30 px, 700 | Jerarquía sobre metadatos. |
| Texto de lectura | 16/24 px, 400 | 17/26 px, 400 | 18/27 px, 400 | Explicaciones, preguntas, resúmenes. |
| Navegación y botón | 16/20 px, 700 | 16/20 px, 700 | 18/23 px, 700 | Etiquetas cortas y verbos claros. |
| Metadato | 13/18 px, 500 | 14/20 px, 500 | 14/20 px, 500 | Día, duración, «Recomendado»; nunca texto esencial por debajo de 14 px si se puede evitar. |

Valores de implementación estimados para una app legible; no son medidas verificadas del CSS de la web. En las capturas el hero domina con un título cercano a 150 px de alto por línea y la sección clara usa un titular cercano a 52 px de alto, pero el zoom y la escala de captura son desconocidos. Reproducir la **jerarquía y proporción**, no esos números. Mantener las etiquetas de módulo tipo `MÓDULO_02` solo si ayudan a orientarse; el contenido principal se escribe en lenguaje natural.

## 5. Retícula, espacio y superficies

- Escala base: `4, 8, 12, 16, 24, 32, 48, 64 px`. Móvil: margen horizontal `16–20 px`, espacio entre secciones `48–64 px`, entre título y contenido `24–32 px`. Tablet: margen `32 px`. Escritorio: margen fluido aproximado `clamp(32px, 4.5vw, 84px)` y ancho de lectura limitado; no estirar párrafos a todo el viewport.
- En la captura de escritorio, el contenido de la sección clara empieza aproximadamente a 84 px del borde y las dos columnas fotográficas tienen una separación amplia. Son observaciones de la imagen, no reglas de CSS copiadas. En la app: una columna en móvil; dos columnas solo cuando el contenido y el ancho lo permiten.
- Separar secciones con cambio de fondo, espacio y jerarquía tipográfica. Usar divisores finos cuando ayuden. Evitar filas repetidas de tarjetas idénticas con sombra.
- Paneles y tarjetas educativas: plano claro u oscuro, borde discreto, radio `0–4 px`, sombra ausente o mínima. En la referencia las fotografías son rectangulares, sin esquinas redondeadas ni elevación visible. Reservar el radio de píldora (`9999px`) para CTA y chips cuando el contenido lo pida.
- Las acciones táctiles miden al menos `44 × 44 px`; objetivo recomendado `48–56 px`. Dejar espacio alrededor y situar la acción de continuación al alcance del pulgar sin ocultar contenido. Respetar áreas seguras del dispositivo.

## 6. Componentes y estados

| Componente | Patrón visual para la app |
| --- | --- |
| Cabecera | Franja oscura compacta con identidad 480 Academy, título/contexto y una acción de navegación clara. En móvil no reproducir las dos barras corporativas ni el menú completo. Iconos simples con etiqueta accesible. |
| Acción principal de estudio | Fondo cian, texto `--ink` en negrita, alto `48–56 px`, radio de píldora. En móvil puede ocupar el ancho útil. La referencia visual es el botón turquesa con contorno oscuro; añadir borde oscuro cuando mejora la definición sobre fondos claros. |
| Acción secundaria | Fondo transparente, borde de 1–2 px y texto con contraste suficiente. En oscuro puede ser cian; en claro usar `--ink`. |
| Acento coral | Banda o plano geométrico y, de forma selectiva, una acción destacada. Para botón de texto normal usar `--ink`; no usar coral para todos los botones ni solo para errores. |
| Tarjeta de curso | Título fuerte, imagen autorizada si aporta contexto, progreso y acción legible. Superficie plana, borde discreto, sin ilustración genérica de catálogo. |
| Módulo de itinerario | Día/sesión y estado «Recomendado» u «Opcional» escritos en texto, motivo visible, orden claro. Usar acentos como apoyo y no como único indicador. |
| Vídeo y pregunta | Medio visual rectangular; pregunta sobre superficie que contraste con su sección. Respuesta seleccionada con borde y estado textual; acierto en verde, error con mensaje claro. |
| Progreso y recompensa | Barra o hito con verde como avance y texto/porcentaje. La montaña conserva la geometría y los estados fijados en `docs/MONTANA.md`. |
| Carga, vacío y error | Mantener el contexto y el siguiente paso visible. Mensajes breves, sin depender de color; reservar espacio para evitar saltos de diseño. |

Estados obligatorios de controles: reposo, hover (si hay puntero), foco visible, activo, deshabilitado y carga. El foco debe verse tanto en claro como en oscuro y no depender solo de una línea cian sobre blanco. No usar animación para comunicar una respuesta sin texto. Respetar `prefers-reduced-motion`; duración orientativa de transiciones `150–200 ms`, conservada de la guía anterior.

## 7. Fotografías, iconos y geometría

- En un hero oscuro, una fotografía puede pasar a blanco y negro y recibir una capa oscura para mantener texto blanco legible. Verificar el contraste sobre el recorte real en móvil y escritorio; no colocar texto sobre rostros.
- En una sección clara, combinar un panel monocromo y otro en color cuando exista material autorizado y el contenido lo justifique. No aplicar filtros a fotos del alumno, miniaturas de vídeo o evidencias educativas si cambian su significado.
- Si no hay licencia o activo aprobado, usar una composición tipográfica y geométrica propia. No descargar fotos o reconstruir logotipos a partir de capturas. El documento anterior menciona `480 Color White fondo.svg`, pero ese archivo no está en este repositorio: verificar ubicación y autorización antes de usarlo.
- Los cheurones grises se mantienen detrás del contenido, con contraste bajo; los planos coral se usan como acento, no como fondo permanente de texto. En móvil reducirlos o retirarlos si compiten con los controles.
- Iconos de trazo sencillo y grosor consistente. SVG propio o recurso autorizado, tamaño visible de `20–24 px`, zona táctil ≥ `44 px`. No copiar los iconos sociales ni los widgets flotantes de la web corporativa: no pertenecen al flujo de estudio.

## 8. Responsive y navegación

| Ancho de comprobación | Composición esperada | Navegación y acción |
| --- | --- | --- |
| Móvil estrecho: `320–390 px` | Una columna, titulares que parten bien, imagen recortada sin perder el sujeto, margen `16–20 px`. | Cabecera compacta; siguiente acción visible y alcanzable; sin scroll horizontal ni controles superpuestos. |
| Tablet: `768–834 px` | Más aire y, cuando aporta claridad, dos columnas para curso/imagen o lista/detalle. | Mantener títulos y botones legibles; no dejar una barra corporativa comprimida. |
| Escritorio: `1280–1440 px` | Ancho de lectura controlado, secciones alternas y pares editoriales de imagen/texto. | Cabecera de aplicación, no menú de marketing; foco y hover visibles. |

Estos puntos son **anchos de validación**, no breakpoints obligatorios. Elegir el cambio de layout según el contenido. Comprobar también zoom al 200 %, orientación horizontal, teclado y `prefers-reduced-motion`. Nunca bloquear la navegación hasta reproducir todos los vídeos: la regla de avance pertenece a `SPEC.md`.

## 9. Procedimiento de validación visual

Para cada pantalla nueva o cambio visual:

1. Registrar la historia de usuario, el estado de pantalla y los componentes reutilizados. Tener a mano las dos capturas y esta guía. Si las capturas no están disponibles para el revisor, señalar que la comparación directa queda pendiente; la descripción de este documento no la sustituye.
2. Ejecutar la aplicación por el procedimiento del repositorio y capturar la **pantalla real**, no solo el HTML ni un mockup, en móvil `375 × 812`, tablet `768 × 1024` y escritorio `1440 × 900` como mínimo. Añadir `320 px` si hay riesgo de desbordamiento. Usar el mismo estado de datos y ocultar datos personales antes de compartir las capturas.
3. Comparar lado a lado con las referencias, adaptando su lenguaje visual al formato: jerarquía de titulares, franjas claras/oscuras, proporción y tratamiento de imágenes, coral/cian/verde, geometría, tarjetas planas, botones, cabecera, márgenes y densidad. No exigir similitud de píxel a píxel entre una landing de escritorio y una app móvil.
4. Revisar los estados interactivos (foco, seleccionado, carga, error, vacío), el contraste de texto, áreas táctiles, recortes y ausencia de solapamientos. Probar con teclado y lector de pantalla cuando estén disponibles.
5. Registrar diferencias con captura, viewport, componente, evidencia y corrección concreta; priorizar **P1** si impiden uso o lectura, **P2** si desfiguran la identidad o rompen responsive, **P3** si son ajustes de pulido. Corregir y volver a capturar. Los tests funcionales no sustituyen esta revisión.
6. Antes de aprobar una pantalla, pedir revisión humana de fidelidad visual con las referencias disponibles. Informar exactamente qué capturas y tamaños se verificaron y qué quedó sin comprobar.

## 10. Relación con lo ya documentado

- Se conservan la escala base de 4 px, el mínimo táctil de 44 px, DM Sans como fuente disponible, la geometría simple y las transiciones breves.
- Se corrige el modo oscuro universal, el verde como CTA por defecto, el coral reservado a errores y las tarjetas oscuras redondeadas como patrón único: contradicen las capturas.
- `docs/MONTANA.md` y `docs/CERTIFICADO.md` contienen decisiones explícitas de lienzo oscuro y composición que no se cambian aquí. Antes de rediseñar esos entregables hay que revisar sus reglas con el equipo.
- No existe aún una biblioteca de componentes ni un archivo de configuración Tailwind compartido en el repositorio. Los tokens de esta guía orientan las siguientes implementaciones; al extraerlos a código, evitar duplicación y documentar la ubicación real.

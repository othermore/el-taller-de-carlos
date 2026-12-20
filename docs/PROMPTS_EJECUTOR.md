# Prompts para el Agente Ejecutor

Copia y pega el prompt correspondiente en una sesión del **Agente Ejecutor** (modelo rápido/económico) sobre este mismo espacio de trabajo (`/Users/antoniomg/Documents/Amigo Invisible Carlos`).

---

## Prompt 1 — FASE 1: Generación de SVGs (Editables + Cricut) y Vista Previa Visual 1:1 *(Recomendado lanzar primero)*

```markdown
Actúa como el **Agente Ejecutor Técnico** del proyecto «EL TALLER DE CARLOS» en el directorio actual (`/Users/antoniomg/Documents/Amigo Invisible Carlos`).

### 1. Lectura obligatoria antes de programar
Lee íntegramente estos tres archivos que definen el contrato de arquitectura y diseño:
1. `AGENTS.md`
2. `config.json`
3. `docs/TECHNICAL_SPEC.md`

### 2. Tu objetivo en esta Fase 1
Implementar el motor vectorial paramétrico en Python (`/opt/homebrew/bin/python3`, usando únicamente librería estándar + `/opt/homebrew/bin/rsvg-convert`, sin instalar paquetes externos) y generar todos los entregables vectoriales y la vista previa visual a escala 1:1 para revisión de diseño:

1. **`src/svg_primitives.py`**:
   - Constructores limpios de SVG en milímetros (`width="{W:.2f}mm" height="{H:.2f}mm" viewBox="0 0 {W:.2f} {H:.2f}"`).
   - Conversor automático de SVG editable (`<text font-family="DIN Condensed">`) a SVG puro para Cricut Design Space ejecutando `/opt/homebrew/bin/rsvg-convert -f svg`, parseando los `<path>` resultantes, reescalando todas las coordenadas de `d` por `25.4 / 96.0` a milímetros exactos, eliminando `<defs>`/`<clipPath>`/trazos y asegurando `stroke="none"` y `fill` exacto del color de vinilo, sin ningún elemento `<text>` ni solape destructivo.

2. **`src/tool_silhouettes.py`**:
   - Generadores paramétricos modulares (registrados en un diccionario limpio `SILHOUETTE_BUILDERS` fácil de ampliar en el futuro con nuevas herramientas) de alta calidad estética industrial (proporciones reales de taller, chaflanes suaves, calados `fill-rule="evenodd"`, puentes `>= 2.2 mm` y textos `>= 13 mm` en `DIN Condensed Bold` para pelado fácil) para las **15 piezas** definidas en `config.json` (`vinyl_items` `01` a `15`).
   - Los conjuntos múltiples (`04_leyenda_destornilladores`, `12_etiquetas_brocas`, `14_juego_llaves_fijas`, `15_juego_llaves_allen`) deben mantener sus sub-elementos separados `>= 6–8 mm` sin barras continuas que los unan a la fuerza, permitiendo a Carlos tanto transferirlos de una vez como recortar etiquetas o llaves sueltas con tijera.
   - `05_fondo_caja_moko` debe calcular todas sus dimensiones dinámicamente a partir de `parameterized_accessories.moko_magnetic_box` en `config.json` (incluyendo las muescas de enrase donde apoya el borde superior de la caja MoKo y las siluetas de lápiz de carpintero, rotulador grueso, regla graduada y escuadra asomando por encima).
   - Exportar las 15 piezas tanto en `output/svg_editable/` (con capas `<g id="...">` bien nombradas y `<text>` editable para ArtCraft) como en `output/svg_cricut/` (100% curvas `<path>` limpias y fondo transparente).

3. **`src/layout_and_nesting.py`**:
   - Generar las 3 hojas de anidado para Cricut Maker 3 Smart Vinyl en `output/svg_cricut/`:
     - `corte_rojo.svg` (`ancho <= 290 mm`, cabecera roja rotada 90°).
     - `corte_blanco.svg` (`ancho <= 290 mm`, cabecera blanca rotada 90°).
     - `corte_amarillo_maiz.svg` (`ancho = 290.0 mm`, `largo <= 1420.0 mm`, empaquetando las 13 piezas amarillas con canales rectos libres `>= 10 mm` para recortar con tijera cada pegatina, sin marcos ni líneas guía que Cricut pudiera cortar).
   - Generar `output/svg_cricut/README_CRICUT.md` en español con la tabla exacta de medidas (`ancho × alto` en `mm` y `cm`) de cada archivo para verificar escala 1:1 al importar en Cricut Design Space.

4. **`src/preview_generator.py`**:
   - Generar en `output/preview/`:
     - `plano_general_4_paneles.svg` y `.png` (`rsvg-convert -w 2400`): alzado a escala 1:1 (`1618 × 800 mm`) rotulado explícitamente como **«PROPUESTA ORIENTATIVA DE DISTRIBUCIÓN — ESCALA 1:1 (CONFIGURACIÓN 100% LIBRE)»**, mostrando los 4 paneles Gris Gu (`#2B2E31`) con separación de `10 mm`, cotas principales, los 16 tapatornillos a `30 mm` de los cantos, los accesorios negros y los vinilos de ejemplo colocados.
     - `catalogo_siluetas.svg` y `.png` (`rsvg-convert -w 2200`): tarjetas individuales sobre fondo Gris Gu de las 15 piezas modulares de ejemplo con su nombre, archivo y cotas en `mm`.
     - `nesting_cricut_preview.svg` y `.png` (`rsvg-convert -w 2000`): vista de aprovechamiento de los 3 rollos Smart Vinyl (`330 × 1520 mm`, zona útil `290 mm` y vinilo sobrante para futuras siluetas a medida).
     - `preview_taller_carlos.html`: panel interactivo en español que explique que la distribución general es un ejemplo orientativo, muestre el plano general (con botón interactivo JS para ocultar/mostrar los accesorios físicos sobre los vinilos), el catálogo de las 15 siluetas y las 3 hojas de corte Cricut.

5. **`src/verify_outputs.py` y `src/build_all.py`**:
   - Implementar `src/build_all.py --phase 1` y todas las comprobaciones automáticas de Fase 1 especificadas en la Sección 7 de `docs/TECHNICAL_SPEC.md` (incluyendo validación de XML, dimensiones `mm`, cero `<text>`/`stroke` en `svg_cricut/`, límites `<= 290 × 1500 mm`, cero colisiones en paneles/esquinas/nesting y test de re-parametrización de la caja MoKo).

### 3. Reglas estrictas de código y entrega
- Escribe todo el código Python (variables, funciones, clases y docstrings) en **inglés**, y todos los textos visibles de vinilos, HTML, `README_CRICUT.md` y mensajes al usuario en **español**.
- Ejecuta `/opt/homebrew/bin/python3 src/build_all.py --phase 1` y `/opt/homebrew/bin/python3 src/verify_outputs.py --phase 1`.
- No des por finalizada la tarea hasta que `verify_outputs.py --phase 1` termine con **0 errores** y hayas comprobado visualmente con `read_file` los PNGs generados (`plano_general_4_paneles.png`, `catalogo_siluetas.png` y `nesting_cricut_preview.png`) para corregir cualquier defecto visual, solape o proporción extraña.
```

---

## Prompt 1B — ACTUALIZACIÓN FASE 1: Sistema Tricolor + «SILICONA» sobre Cartucho + Ajustes Cricut *(Lanzar ahora antes de Fase 2)*

```markdown
Actúa como el **Agente Ejecutor Técnico** del proyecto «EL TALLER DE CARLOS» en `/Users/antoniomg/Documents/Amigo Invisible Carlos`.

### 1. Lectura obligatoria
Lee las actualizaciones recién aplicadas por el Agente Arquitecto en:
1. `config.json` (nuevos campos `label_color_key`, `tip_specs`, `category_specs`, `layered_multicolor` en las 16 piezas, manteniendo intacta la distribución apretada de los 4 paneles).
2. `docs/TECHNICAL_SPEC.md` (Secciones 2.2.B, 3, 4, 5 y 7 actualizadas al **Sistema Tricolor** y a las correcciones de auditoría de Cricut Design Space).

### 2. Cambios exactos a implementar

1. **Soporte Multicolor en `src/svg_primitives.py`**:
   - Actualizar `extract_cricut_paths_from_editable` y `convert_editable_svg_to_cricut` para **no sobrescribir todos los `<path>` con un único color**: parsear el `fill="rgb(r%, g%, b%)"` o hex emitido por `rsvg-convert -f svg` y mapearlo al hex exacto más cercano de `config["palette"]` (`#D62828`, `#F4F4F0` o `#F4B41A`).
   - En cada SVG individual de `output/svg_cricut/<filename>.svg`, agrupar los `<path>` por color (`<g id="{item_id}_yellow">`, `<g id="{item_id}_white">`, `<g id="{item_id}_red">`) para que Cricut Design Space separe los colores automáticamente si se importa una pieza suelta.

2. **Sistema Tricolor y Pistola de Silicona en `src/tool_silhouettes.py`**:
   - **Textos y calibres en Blanco Mate (`#F4F4F0`)** leyendo `label_color_key` de `config.json` en:
     - `03_sierra_de_arco`: silueta amarilla + palabra `SIERRA` en **Blanco**.
     - `09_cuter_grande` y `10_cuter_pequeno`: siluetas amarillas + números `18` y `9` en **Blanco**.
     - `11_flexometro`: carcasa amarilla con ventana calada + `5M` en **Blanco**.
     - `14_juego_llaves_fijas`: 5 llaves amarillas + calibres `6-7 · 8-9 · 10-11 · 12-13 · 14-15` en **Blanco**.
     - `15_juego_llaves_allen`: estuche y llaves Allen amarillas + título `ALLEN` en **Blanco**.
   - **Puntas de destornillador en 3 colores (`04_leyenda_destornilladores`)** leyendo `tip_specs`:
     - `PLANO` (icono + texto) en **Amarillo Maíz**; `PH1` y `PH2` en **Rojo Mate**; `PZ1` y `PZ2` en **Blanco Mate**; `TORX` en **Amarillo Maíz**.
   - **Etiquetas de brocas en 3 colores (`12_etiquetas_brocas`)** leyendo `category_specs`:
     - `METAL` (+ su corchete) en **Blanco Mate**; `MADERA` (+ su corchete) en **Amarillo Maíz**; `HORMIGÓN` (+ su corchete) en **Rojo Mate**.
   - **Palabra `SILICONA` puesta SOBRE la silueta de `13_pistola_silicona`**:
     - Eliminar el texto externo izquierdo y la barrita lateral que estaban fuera de la pistola, manteniendo el eje central de la cuna y la boquilla exactamente en `x_local = 86.0 mm` (para que siga alineado con el imán estabilizador `cx_mm = 282.0` en Panel 1).
     - Ensanchar ligeramente la ventana abierta de la cuna (`x = 68.5..103.5`, ancho `35.0 mm`) y el cartucho macizo amarillo interior (`x = 73.5..98.5`, ancho `25.0 mm`, `y = 73.5..180.5`) en **Amarillo Maíz**.
     - Colocar `SILICONA` (`cap_h = 14.5 mm`, rotada `-90°`) en **Rojo Mate (`#D62828`)** centrada directamente **encima del cartucho amarillo** (`cx = 86.0, cy = 127.0`).

3. **Anidado Tricolor por Sub-Piezas y Escala Exacta Cricut en `src/layout_and_nesting.py` *(Corrección de Auditoría #1)***:
   - Extraer de las 16 piezas sus sub-componentes por color (`#D62828` → `corte_rojo.svg`, `#F4F4F0` → `corte_blanco.svg`, `#F4B41A` → `corte_amarillo_maiz.svg`).
   - Dentro de una misma pieza y color: mantener unidos en una sola sub-pieza pre-espaciada los elementos cuya brecha sea `<= 45 mm` (así `PH1+PH2` rojos van juntos, `PZ1+PZ2` blancos van juntos y `6-7..14-15` blancos van juntos en una tira), pero **separar en sub-piezas independientes** bloques del mismo color cuya brecha supere `45 mm` (como `PLANO` y `TORX` amarillos en `04`, evitando desperdiciar un hueco vacío de 20 cm en el rollo amarillo).
   - Normalizar cada sub-pieza a su *tight bounding box* `(0, 0)..(tight_w, tight_h)` antes de empaquetar con canales de tijera `>= 10 mm`.
   - **Recorte final exacto de cada hoja `corte_*.svg`:** trasladar todos los `<path>` de la hoja por `(-gx0, -gy0)` y fijar `width="{gx1-gx0:.2f}mm" height="{gy1-gy0:.2f}mm" viewBox="0 0 {gx1-gx0:.2f} {gy1-gy0:.2f}"` sin márgenes fantasma vacíos, para que el tamaño que muestra la barra superior de **Cricut Design Space** coincida **a `0.01 cm`** con `README_CRICUT.md`. Reportar también en `README_CRICUT.md` el *tight bbox* real en `cm` de las 16 piezas individuales.

4. **Corrección Visual de Etiquetas en `src/preview_generator.py` *(Corrección de Auditoría #2)***:
   - Actualizar `plano_general_4_paneles`, `catalogo_siluetas`, `nesting_cricut_preview` y `preview_taller_carlos.html` para mostrar fielmente todos los colores reales de cada pieza y las 3 hojas tricolor.
   - En `nesting_cricut_preview.svg`, colocar las pastillas identificadoras de cada sub-pieza de forma que **no tapen ninguna letra ni tilde** (corrigiendo el solape anterior sobre la `Ó` de `HORMIGÓN`).

5. **Validación Ampliada en `src/verify_outputs.py`**:
   - Validar las 3 hojas (`corte_rojo.svg`, `corte_blanco.svg`, `corte_amarillo_maiz.svg`): cero colisiones y separación `>= 6.0 mm` en **las tres hojas** (no solo en la amarilla), presencia de todas las sub-piezas esperadas por color, coincidencia `±0.1 mm` entre `width`/`height` de cada `corte_*.svg` y el *tight bbox* real de sus `<path>`, y cero solapes entre `<path>` del mismo color.

### 3. Verificación antes de entregar
- Ejecuta `/opt/homebrew/bin/python3 src/build_all.py --phase 1` y `/opt/homebrew/bin/python3 src/verify_outputs.py --phase 1` hasta obtener **0 errores**.
- Inspecciona con `read_file` los 3 PNGs regenerados (`plano_general_4_paneles.png`, `catalogo_siluetas.png` y `nesting_cricut_preview.png`) confirmando los 3 colores, la palabra roja `SILICONA` centrada sobre el cartucho amarillo y que ninguna etiqueta tape tildes o letras.
```

---

## Prompt 2 — FASE 2: Manual de Montaje e Instalación en LaTeX (PDF A4) + Anexos Recortables *(Lanzar tras aprobar la Vista Previa Tricolor de Fase 1B)*

```markdown
Actúa como el **Agente Ejecutor Técnico** del proyecto «EL TALLER DE CARLOS» en `/Users/antoniomg/Documents/Amigo Invisible Carlos`.

### 1. Contexto
La Fase 1 (motor SVG, hojas Cricut y vista previa) ya está implementada. Lee `AGENTS.md`, `config.json` (por si se han ajustado medidas tras la revisión) y especialmente la **Sección 6 y Sección 7 (Fase 2)** de `docs/TECHNICAL_SPEC.md`.

### 2. Tu objetivo en esta Fase 2
Generar y compilar el **Manual de Montaje e Instalación en LaTeX (`xelatex`)** con estética industrial limpia y diagramas vectoriales 1:1 embebidos:

1. **`src/manual_diagrams.py`**:
   - Generar desde `config.json` los 4 planos técnicos acotados en SVG y exportarlos a PDF vectorial en `manual/figures/` usando `/opt/homebrew/bin/rsvg-convert -f pdf`:
     - `fig_01_plano_general.pdf`: Alzado acotado completo de los 4 paneles (`161,8 × 80 cm`, juntas `10 mm`) en sus 3 colores reales (Amarillo Maíz, Blanco y Rojo sobre Gris Gu `#2B2E31`), rotulado expresamente como **«EJEMPLO ORIENTATIVO DE DISTRIBUCIÓN (CONFIGURACIÓN 100% LIBRE)»**.
     - `fig_02_cotas_taladrado.pdf`: Cotas exactas de los 16 taladros de esquina (`3,0 cm` a bordes), viñeta del método sin astillado (cinta de carrocero + madera mártir debajo + broca madera con punta centradora **sin percutor**), y plano técnico real de la **rejilla de 4 taladros Yeabett (`39 × 4,5 cm`, fondo `19 cm`, 4 colisos en línea: 2 exteriores a `35,5 cm` + 2 centrales)** en el panel que Carlos elija: avisar del margen lateral ajustado (`3,5 mm` por lado) y mostrar tanto la **Opción Recomendada arriba del todo (`y = 14 mm`)** —donde los **2 tirafondos largos de pared (`Bolsa A`, tacos Fischer `8×40`)** atraviesan los 2 colisos exteriores (`35,5 cm`) anclando rejilla + tablero directos al muro y se refuerzan los **2 colisos centrales con 2 pasantes M5/M6 + arandela ancha + tuerca (`Bolsa C`)**— como la **Opción Independiente** (montada a otra altura con los 4 pasantes M5/M6 de la `Bolsa C`).
     - `fig_03_montaje_mesa_secciones.pdf`: Secciones transversales a escala del espesor de `16 mm` comparando: (A) tirafondo corto `15–16 mm` correcto (`Bolsa D`) vs. tornillo largo original **prohibido** atravesando el tablero, (B) tornillo pasante M5/M6 + arandela de ala ancha + tuerca trasera (`Bolsa C`) de la rejilla de taladros, y (C) las 2 opciones de fijación de la caja magnética MoKo (Opción A desmontable con 2 imanes zalati avellanados vs. Opción B fija con cinta doble cara extrafuerte) con el vinilo amarillo sobresaliendo por detrás.
     - `fig_04_colgado_pared_separadores.pdf`: Sección del anclaje a muro (taco Fischer DuoPower `8×40` + **separador trasero de `6–8 mm`** entre pared y panel para dar holgura a las tuercas traseras de la rejilla de taladros + tirafondo `5×60/70` + tapatornillos antracita, mostrando también cómo arriba en el panel de taladros el tirafondo puede sujetar directamente el coliso exterior de la rejilla) y uso de los **separadores de junta de `10 mm`** entre paneles contiguos.

2. **`src/manual_builder.py` y `manual/el_taller_de_carlos_manual.tex`**:
   - Generar el documento LaTeX A4 completo consumiendo dinámicamente las cifras e inventario de `config.json` (para que cualquier cambio en `config.json`, como las medidas de la caja MoKo, actualice también las cotas del PDF), usando `fontspec` (`DIN Condensed` para titulares/etiquetas y `Helvetica Neue` para cuerpo), `tcolorbox` (`alertaRoja` y `trucoTaller`), `tabularx`, `tikz` y `graphicx`.
   - Cuidar al máximo el diseño editorial industrial (acabado limpio de manual comercial profesional, sin páginas medio vacías accidentales ni cajas cortadas entre páginas) cubriendo las **9 secciones obligatorias** detalladas en `docs/TECHNICAL_SPEC.md` (Sección 6.3):
     1. **Portada** cercana de regalo con estética industrial (`EL TALLER DE` en rojo, `CARLOS` en blanco sobre bloque Gris Gu `#2B2E31`, ficha técnica del sistema `161,8 × 80 cm`).
     2. **Qué incluye tu kit (Checklist por bolsitas):** `Bolsa A`, `Bolsa B`, `Bolsa C`, `Bolsa D` (con aviso resaltado de 16 mm), `Bolsa E`, `Sobre Vinilos` (pack tricolor) + los 4 tableros Gris Gu y los 4 accesorios principales (3 barras magnéticas de 30 cm, PARFCO 35 cm, rejilla Yeabett 39×4,5 cm y caja MoKo).
     3. **Qué herramientas necesitarás de casa** (checklist con casillas).
     4. **Plano general a escala (`161,8 × 80 cm`)** con `fig_01_plano_general.pdf` a gran tamaño, dejando clarísimo con un recuadro destacado que es **solo un ejemplo orientativo de inspiración** y que Carlos tiene libertad total para decidir dónde colocar cada soporte, barra, caja y vinilo.
     5. **Paso 1 — Diseño libre de tu distribución («Paso 0» en mesa/suelo) y Taladrado de los paneles** (van vírgenes sin agujeros: cotas de las 16 esquinas a `3,0 cm`, trucos para taladrar melamina sin astillar, y marcado/taladrado de la rejilla de taladros de `39 × 4,5 cm` explicando el margen lateral de `3,5 mm` y las dos opciones: arriba en `y = 14 mm` compartiendo los 2 tirafondos exteriores de pared + 2 pasantes centrales M5/M6, o en otra altura con los 4 pasantes M5/M6).
     6. **Paso 2 — Montaje modular de soportes en mesa** (`fig_03_montaje_mesa_secciones.pdf`; rejilla de taladros con `Bolsa C`; **`alertaRoja` MUY DESTACADA** ordenando usar **EXCLUSIVAMENTE los tirafondos cortos de `15–16 mm` de la `Bolsa D`** en barras magnéticas y portadestornilladores y descartar los tornillos largos originales; 2 opciones de caja MoKo con imanes zalati o cinta doble cara + uso del adhesivo polímero e imanes sobrantes).
     7. **Paso 3 — Colgado y nivelación en la pared** (`fig_04_colgado_pared_separadores.pdf`; nivelado del primer panel, tacos Fischer DuoPower `8×40`, truco para sujetar los **16 separadores traseros de `6–8 mm`** entre panel y pared, separadores de **`10 mm`** entre paneles para clavar `1 cm` sin medir, y tapatornillos).
     8. **Paso 4 — Vinilos Tricolor de ejemplo, ganchos y trucos de colgado**: explicar el sistema de 3 colores del `Sobre Vinilos` (siluetas amarillas, textos/calibres blancos, código tricolor en brocas y destornilladores, y cómo pegar el rótulo rojo **`SILICONA`** encima del cartucho amarillo de la pistola), limpieza y frotado firme sobre melamina mate, colocación de alcayatas/ganchos (`Bolsa E`) y cuadro `trucoTaller` con los **2 imanes zalati anti-balanceo** para sierra vertical y pistola de silicona, doble alcayata para cúters horizontales, etc.
     9. **Anexos recortables** en las 2 páginas finales independientes:
        - **Anexo 1 (Etiquetas recortables para las bolsitas):** Cuadrícula troquelada (`✂`) de diseño industrial para `BOLSA A`, `BOLSA B`, `BOLSA C`, `BOLSA D` (con alerta roja `MÁX. 16 MM`), `BOLSA E` y `SOBRE VINILOS`.
        - **Anexo 2 (Tarjetón «VALE POR SILUETAS A MEDIDA»):** Cupón/placa industrial troquelado (`✂`) con instrucciones en 3 pasos para que Carlos mande foto cenital con metro de cualquier herramienta nueva y reciba el vinilo cortado a escala 1:1.
   - Compilar 2 pasadas con `/opt/homebrew/bin/xelatex -interaction=nonstopmode` generando `output/manual/EL_TALLER_DE_CARLOS_Manual.pdf`.
   - Renderizar todas las páginas del PDF a PNG (`output/manual/page_01.png`, etc.) mediante `/opt/homebrew/bin/gs -dNOPAUSE -dBATCH -sDEVICE=png16m -r180 -sOutputFile=output/manual/page_%02d.png output/manual/EL_TALLER_DE_CARLOS_Manual.pdf`.

3. **Actualización de `src/build_all.py` y `src/verify_outputs.py`**:
   - Implementar `verify_phase_2` completo en `src/verify_outputs.py` (verificando existencia y peso de `fig_01..fig_04.pdf`, compilación `xelatex` sin errores ni referencias `??`, conteo de páginas A4 entre `8` y `12`, existencia de los PNGs `page_*.png` y prueba de re-parametrización).
   - Soportar `--phase 2` y `--all` en `src/build_all.py` y `src/verify_outputs.py`.
   - Ejecutar `/opt/homebrew/bin/python3 src/build_all.py --all` y `/opt/homebrew/bin/python3 src/verify_outputs.py --all` hasta obtener **0 errores**.
   - **Obligatorio antes de terminar:** Inspeccionar visualmente con `read_file` **cada una** de las imágenes `output/manual/page_*.png` y corregir cualquier `Overfull \hbox`/`\vbox`, texto pisado, figura demasiado pequeña o salto de página feo.
```

---

## Prompt 3 — FASE 3: Planificador Web Interactivo 1:1 para GitHub Pages / Servidor Propio *(Lanzar ahora)*

```markdown
Actúa como el **Agente Ejecutor Técnico** del proyecto «EL TALLER DE CARLOS» en `/Users/antoniomg/Documents/Amigo Invisible Carlos`.

### 1. Lectura obligatoria antes de programar
Lee las secciones nuevas de Fase 3 recién añadidas por el Agente Arquitecto en:
1. `AGENTS.md` (Fase 3 y árbol `output/web/`).
2. `config.json` (incluyendo los nuevos campos `project.web_domain = "taller.kidux.org"` y `project.web_url = "https://taller.kidux.org"`, más el inventario completo de 16 piezas y soportes).
3. `docs/TECHNICAL_SPEC.md` — **Sección 7 (Validaciones Fase 3)** y **Sección 8 (Especificación completa del Planificador Web Interactivo 1:1 + integración de `taller.kidux.org` en el Manual LaTeX)**.

### 2. Tu objetivo en esta Fase 3
Implementar `src/web_planner_generator.py` e integrarlo en `src/build_all.py` (`--phase 3` y `--all`) y `src/verify_outputs.py` (`--phase 3` y `--all`) para generar en **`output/web/`** una aplicación web estática profesional, moderna e industrial, desplegable directamente en **GitHub Pages** o en cualquier **servidor personal** (y funcional incluso abriendo `output/web/index.html` en local), donde Carlos pueda diseñar libremente su taller a escala `1:1` y ver automáticamente las nuevas siluetas que se vayan añadiendo al proyecto:

1. **Arquitectura Estática 100% Portátil y Sincronizada (`src/web_planner_generator.py` → `output/web/`)**:
   - Generar `index.html`, `styles.css`, `app.js`, `data/catalog_bundle.js` (`window.TALLER_CATALOG = ...` con todos los metadatos de `config.json` y el SVG vectorial limpio tricolor de cada pieza y soporte), `data/catalog.json`, `assets/svg/*.svg`, `CNAME` (con `taller.kidux.org` leído de `config.json`), `.nojekyll` y `README_DEPLOY.md`.
   - Usar **exclusivamente rutas relativas (`./...`)** para que funcione en cualquier subcarpeta de GitHub Pages (`https://usuario.github.io/repo/`), en un dominio/servidor propio o mediante doble clic local `file://`.
   - **Extensibilidad automática:** El catálogo web debe construirse dinámicamente iterando sobre `config["vinyl_items"]` y `SILHOUETTE_BUILDERS`, de forma que cuando se añada cualquier nueva herramienta en `config.json` + `src/tool_silhouettes.py` (soportando etiqueta opcional `"is_new": true`) y se ejecute `python3 src/build_all.py --all`, aparezca automáticamente en la web sin editar HTML ni JS.
   - Para conjuntos modulares recortables con tijera (`04_leyenda_destornilladores` y `12_etiquetas_brocas`), exportar tanto la tira completa como los sub-bloques individuales (`PLANO`, `PH1`, `PH2`, `PZ1`, `PZ2`, `TORX` y `HORMIGÓN`, `MADERA`, `METAL`) para poder separarlos en la web con un botón *«Separar etiquetas»*.

2. **Lienzo Interactivo 1:1 (`1618 × 800 mm`) con estética industrial limpia**:
   - Mostrar los **4 paneles Gris Gu (`#2B2E31`)** de `397 × 800 mm` con juntas reales de `10 mm`, cotas principales y los **16 tapatornillos (`Ø 14 mm` a `30 mm` de los cantos)**.
   - Selector para elegir en qué posición (`Panel 1`, `Panel 2`, `Panel 3` o `Panel 4`) va el tablero con la cabecera preinstalada `EL TALLER DE CARLOS`.
   - Arrastre fluido tanto con **ratón como en pantalla táctil (móvil/iPad)** usando **Pointer Events (`pointerdown`, `pointermove`, `pointerup`)**, más Zoom (`+`, `-`, `Ajustar`), rejilla milimétrica conmutable (`Off` / `1 cm` / `5 cm`) y *snap* opcional (`1 mm` / `5 mm` / `Libre`).
   - Permitir mover, añadir y devolver al cajón **todos los soportes físicos** (Rejilla 4 taladros Yeabett `390 × 45 mm`, Portadestornilladores PARFCO `350 × 42 mm`, las 3 barras magnéticas de `300 × 40 mm`, Caja MoKo `125 × 120 mm` y hasta 12 imanes redondos `zalati` `Ø 16 mm`) y **todas las siluetas de vinilo**.
   - Conmutador **«Espacio de herramientas reales»** (muestra la envolvente punteada de los 4 taladros colgados `18 cm` bajo la rejilla Yeabett y los mangos `9,8 cm` arriba / puntas `14,8 cm` abajo en el PARFCO) y conmutador **«Modo Rayos X (ocultar soportes)»**.

3. **Rotación Completa de Formas, Inspector de Pieza, Avisos Técnicos, Bocetos Propios y Compartir Diseño**:
   - **Rotación interactiva de 1.ª clase en todas las formas (vinilos, bocetos propios y soportes):**
     - Giro siempre respecto al **centro geométrico `(cx, cy)`** de la pieza para probar cualquier orientación (vertical, horizontal o diagonal).
     - Incluir **tirador visual de giro (`⟳`) directamente sobre la pieza seleccionada en el lienzo** (arrastrable con ratón y dedo táctil, con *snap* angular a múltiplos de `15°`/`90°` o libre `1°`), **barra flotante rápida** (`↺ -90°`, `↻ +90°`, `180°`, `⇄ Espejo`), control numérico/slider `0°–360°` en el inspector y atajos de teclado **`R`** (`+90°`) / **`Shift+R`** (`-90°`).
     - **Recálculo geométrico obligatorio tras rotar:** las cotas `X / Y` respecto a los cantos del panel, los límites de tablero, los cruces de junta de `10 mm`, las colisiones con tapatornillos y la tabla de cotas exportada deben usar la **caja envolvente ya rotada** (`rot_W = |W·cos θ| + |H·sin θ|`, `rot_H = |W·sin θ| + |H·cos θ|`), mostrando también el ángulo `θ°` en la hoja de montaje.
   - **Inspector de selección:** muestra `Panel (1–4)`, coordenadas exactas `X` e `Y` en `cm` (y `mm`) desde los bordes izquierdo y superior de ese panel (editables numéricamente y con flechas de teclado), ángulo `°`, volteo horizontal (*espejo*), separar etiquetas (en `04` y `12`), devolver al cajón y Deshacer (`Ctrl/Cmd+Z`).
   - **Avisos técnicos en tiempo real (no bloqueantes):** resaltar si una pieza pisa un tapatornillo de esquina (con nota especial positiva si es la rejilla Yeabett arriba en `y ≈ 14 mm` aprovechando los tirafondos exteriores a `35,5 cm`), si cruza una junta de `10 mm` o si se sale del tablero.
   - **Catálogo lateral clasificado:** pestañas/filtros para *Soportes del Kit*, *En tu Sobre Inicial* (`include_in_initial_cut: true`), *Disponibles con tu Vale / Nuevas* (`include_in_initial_cut: false` o `is_new: true`), más un creador **«+ Añadir boceto de herramienta propia»** (`Nombre`, `Ancho cm × Alto cm`) para que Carlos pruebe cualquier herramienta extra suya a escala 1:1.
   - **Persistencia y exportación sin backend:**
     - Autoguardado en `localStorage` + botones *«Cargar Ejemplo del Manual»* y *«Vaciar Paneles (solo título)»*.
     - **«Compartir enlace (WhatsApp)»**: comprime el estado completo del diseño (incluidos bocetos propios y piezas del Vale usadas) en el hash `#design=...` de la URL y lo copia al portapapeles para restaurarlo al abrir el enlace.
     - **«Hoja de Cotas de Mi Diseño» + «Descargar PNG»**: modal/vista imprimible con la tabla exacta en `cm` panel por panel de dónde atornillar cada soporte y pegar cada vinilo según el diseño actual de Carlos, y exportación a imagen PNG.

4. **Integración de `taller.kidux.org` (+ Código QR) en el Manual LaTeX (`src/manual_builder.py`)**:
   - Actualizar `src/manual_builder.py` leyendo `project.web_domain` (`taller.kidux.org`) y `project.web_url` (`https://taller.kidux.org`) desde `config.json` y usando `\usepackage{qrcode}` (ya instalado en TeX Live 2026):
     - **Página 1 (Portada):** Mencionar el planificador web interactivo **`taller.kidux.org`**.
     - **Página 3 (Plano General Orientativo):** Añadir un **QR vectorial compacto (`\qrcode[height=16mm]{https://taller.kidux.org}`)** integrado con el aviso de configuración libre invitando a Carlos a entrar en **`taller.kidux.org`** para mover y rotar soportes y siluetas a escala 1:1 antes de taladrar.
     - **Página 4 (Paso 1 — Paso 0):** Mencionar que puede diseñar primero en **`taller.kidux.org`** y obtener su hoja de cotas en `cm`.
     - **Página 9 (Tarjetón «VALE POR SILUETAS A MEDIDA»):** Integrar de forma elegante en el tarjetón un **QR compacto + `taller.kidux.org`** explicando que ahí aparecerán también las nuevas siluetas que se le vayan haciendo y que puede enviar su enlace de diseño por WhatsApp.
   - **Importante de maquetación:** Ajustar espaciados con precisión para que el PDF conserve exactamente sus **9 páginas limpias** sin desbordar a una página 10 ni producir errores `Overfull`, recompilando el PDF y regenerando `output/manual/page_01..09.png` para comprobarlo visualmente con `read_file`.

5. **Verificación obligatoria (`src/verify_outputs.py --all`)**:
   - Implementar `verify_phase_3` según la Sección 7 de `docs/TECHNICAL_SPEC.md` (existencia de archivos web incluido `CNAME` = `taller.kidux.org`, presencia de `taller.kidux.org` en el `.tex` y PDF de 9 páginas exactas, rutas 100% relativas sin `/Users/`, presencia de las 16 piezas y soportes en el catálogo, test en memoria inyectando una herramienta futura `99_herramienta_futura` y comprobación de sintaxis JS con `/opt/homebrew/bin/node --check`).
   - Ejecutar `/opt/homebrew/bin/python3 src/build_all.py --all` y `/opt/homebrew/bin/python3 src/verify_outputs.py --all` hasta obtener **0 errores** en las Fases 1, 2 y 3, e inspeccionar visualmente con `read_file` las páginas modificadas del PDF (`page_01.png`, `page_03.png`, `page_04.png`, `page_09.png`).
```

---

## Prompt 4 — ACTUALIZACIÓN V1.3: Medidas Reales (MoKo 3 Partes, Barras 31×2,2 cm / 24,5 cm, Rejilla 35–36 cm), Transfer Tape y Pegatinas Brother MFC-L2710DW *(Lanzar ahora)*

```markdown
Actúa como el **Agente Ejecutor Técnico** del proyecto «EL TALLER DE CARLOS» en `/Users/antoniomg/Documents/Amigo Invisible Carlos`.

### 1. Lectura obligatoria antes de programar
Lee las actualizaciones recién aplicadas por el Agente Arquitecto en:
1. `config.json` (nuevas medidas reales de `moko_magnetic_box` con bolsillo `75 mm` + respaldo `45 mm` y fijación por cinta doble cara, `magnetic_bar_30cm` de `310 × 22 mm` con pista magnética útil de `245 mm`, `yeabett_drill_holder` con colisos exteriores entre `35 y 36 cm`, `SOBRE VINILOS` con *Transfer Tape*, y bloque `sticker_sheet_brother`).
2. `docs/TECHNICAL_SPEC.md` — **Sección 9 completa (`9.1` a `9.5`)**, que prevalece sobre cotas anteriores.

### 2. Cambios exactos a implementar

1. **Caja MoKo Escalonada (`12,5 × 7,5 + 4,5 cm`) y Kit de 3 Vinilos (`05_fondo_caja_moko.svg`)**:
   - Actualizar `resolve_dynamic_config` (`src/svg_primitives.py`) y `build_05_...` (`src/tool_silhouettes.py`) para generar `05_fondo_caja_moko.svg` (`width = width_mm + 2*topper_side_extension_mm = 135.0 mm`, `height = topper_protrusion_above_mm + height_mm = 170.0 mm`, `y_mm = hw_moko_box.y_mm - topper_protrusion_above_mm`) compuesto por **3 zonas planas independientes sin solapes**:
     - **Zona 1 (Coronación sobre la madera, `y_local = 0..54.5 mm`, Amarillo Maíz):** `50.0 mm` visibles encima de los `12 cm` de la caja (puntas de lápiz de carpintero, rotulador, regla graduada y escuadra) + `4.5 mm` de pestaña tras el borde superior con muescas laterales de enrase en `y = 50.0 mm`.
     - **Zona 2 (Respaldo superior de plástico `12,5 × 4,5 cm`, `y_local = 61.5..88.5 mm`, `113 × 27 mm` centrada, Amarillo Maíz):** Escala/regla milimetrada técnica horizontal (`>= 2.4 mm` grosor) + indicador de los 2 compartimentos.
     - **Zona 3 (Frontal del bolsillo `12,5 × 7,5 cm`, `y_local = 105.0..160.0 mm`, `113 × 55 mm` centrada, Amarillo Maíz + Blanco Mate):** Marco esquinado e iconos de compartimentos en **Amarillo Maíz** + rótulo **`MARCADO`** (`>= 14.5 mm` alto) en **Blanco Mate**.
   - En `src/layout_and_nesting.py`: asegurar que las **3 sub-piezas amarillas** de `05_fondo_caja_moko` se separen como 3 sub-trabajos compactos independientes (con canales de tijera `>= 10 mm`) en `corte_amarillo_maiz.svg` (y `MARCADO` en `corte_blanco.svg`).
   - En `src/preview_generator.py`, `src/manual_diagrams.py` y `src/web_planner_generator.py`: dibujar la caja MoKo con su escalón real (`45 mm` respaldo + `75 mm` bolsillo), **renderizar visibles encima de las caras de plástico de la caja las Zonas 2 y 3 del vinilo** (ocultando solo los `4.5 mm` de pestaña de la Zona 1), permitir `✂ Separar` las 3 zonas de MoKo en la web, e indicar siempre fijación con **cinta de doble cara extrafuerte (`Bolsa E`)** (eliminando la opción de 2 imanes zalati para la caja MoKo en diagramas y textos).

2. **Barras Magnéticas Reales (`310 × 22 mm`, imán activo `245 mm`) y Rejilla Taladros (`35–36 cm`)**:
   - Ajustar `12_etiquetas_brocas.svg` a `242.0 × 28.0 mm`, `14_juego_llaves_fijas.svg` a `172.0 × 222.0 mm` y `15_juego_llaves_allen.svg` a `62.0 × 178.0 mm` (manteniendo letras `>= 13.0 mm` y puentes `>= 2.2 mm`) para que quepan 100% dentro de los **`245.0 mm` de pista magnética central**.
   - En vistas previas, diagramas del manual (`fig_01`, `fig_03`) y web `taller.kidux.org`: dibujar cada barra a `310 × 22 mm` distinguiendo visualmente la **pista magnética central de `24,5 cm`** de las **2 orejetas laterales no magnéticas de `3,25 cm` con sus agujeros de tornillo**.
   - En `fig_02_cotas_taladrado.pdf` y Paso 1 del manual: indicar que los colisos exteriores de la rejilla de `39 cm` están **entre `35 y 36 cm`** (`~1,85–2,35 cm` a los cantos laterales, más abiertos que los `3 cm` estándar), por lo que es obligatorio marcar usando la propia rejilla como plantilla.

3. **Transfer Tape y Separación de PDFs (Imprenta vs. Brother MFC-L2710DW en Casa) en `src/manual_builder.py`**:
   - Actualizar el **Paso 4** del manual explicando el uso de la **cinta transportadora (*Transfer Tape*)** (indicando que algunas piezas con letras ya pueden venir preparadas con ella puesta y que se incluyen tiras reutilizables en el sobre).
   - Generar **3 PDFs separados** en `output/manual/`:
     1. **`EL_TALLER_DE_CARLOS_Manual.pdf` (`8` páginas A4 — Para Imprenta):** Págs. 1–7 Manual en color (papel 100g) + Pág. 8 Tarjetón del Vale (sin la hoja de pegatinas de bolsas).
     2. **`VALE_SILUETAS_CARLOS_A4.pdf` (`1` página A4 — Para Imprenta en cartulina):** Solo la página del Tarjetón del Vale con QR a `taller.kidux.org`.
     3. **`PEGATINAS_BOLSAS_A4_4x105x148_Brother.pdf` (`1` página A4 — Para imprimir en casa en Brother MFC-L2710DW):** Maquetada con `geometry` `margin=0mm` y `tikz` exacto sobre los **4 cuadrantes adhesivos de `105,0 × 148,5 mm`**, respetando **`>= 8.0 mm` de margen blanco en los 4 bordes exteriores del A4** (la Brother no imprime a sangre) y **`>= 4.5 mm` a cada lado de los cortes centrales `x=105` e `y=148.5`**, en **alto contraste Blanco y Negro puro para láser monocromo**, con marcas de corte `✂` a `74.25 mm` en 3 cuadrantes (`BOLSA A` + `BOLSA B`; `BOLSA C` + `BOLSA E`; `BOLSA D` + `SELLO KIT EL TALLER DE CARLOS`) y el 4.º cuadrante completo (`105 × 148.5 mm`) para **`SOBRE VINILOS + TRANSFER TAPE`**.
   - Renderizar PNGs con `gs` tanto de las 8 páginas del manual (`page_01..08.png`) como de la hoja de pegatinas Brother (`pegatinas_brother_page_01.png`).

4. **Actualización de `src/verify_outputs.py` y Verificación Visual**:
   - Actualizar el test dinámico de MoKo (`width_mm + 2 * topper_side_extension_mm`: `125 -> 145 mm` da `135 -> 155 mm`) y validar la existencia y conteo exacto de páginas de los 3 PDFs (`8`, `1` y `1`).
   - Ejecutar `/opt/homebrew/bin/python3 src/build_all.py --all` y `/opt/homebrew/bin/python3 src/verify_outputs.py --all` hasta obtener **0 errores** en las 3 fases.
   - Inspeccionar visualmente con `read_file`: `plano_general_4_paneles.png`, `catalogo_siluetas.png`, `nesting_cricut_preview.png`, las páginas actualizadas del manual (`page_02..08.png`) y muy especialmente **`pegatinas_brother_page_01.png`** comprobando que ninguna línea toca los `8 mm` exteriores ni cruza involuntariamente `x = 105 mm` o `y = 148,5 mm`.
```



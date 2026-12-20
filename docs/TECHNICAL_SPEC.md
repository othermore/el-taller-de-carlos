# Especificación Técnica Cerrada — «EL TALLER DE CARLOS»

Este documento define las instrucciones exactas de ingeniería, geometría vectorial, compatibilidad con **Cricut Maker 3** y maquetación editorial en **LaTeX (`xelatex`)** que debe seguir el **Agente Ejecutor**.

---

## 1. Filosofía Modular y Carácter Orientativo del Plano General (`1618 × 800 mm`)

### 1.1 Premisa fundamental del regalo
- **Libertad total de configuración para Carlos:** Lo **único** que va preinstalado en la madera es el rótulo **`EL TALLER DE CARLOS`** en la parte superior de un tablero (Panel 2 en el ejemplo). Los 4 tableros se entregan **vírgenes (sin ningún agujero)** y todos los accesorios (soporte de taladros Yeabett, portadestornilladores PARFCO, 3 barras magnéticas, caja MoKo, ganchos e imanes) más el **pack inicial de vinilos de ejemplo** se entregan sueltos en sus bolsitas/sobre.
- Carlos decidirá libremente **dónde colocar tanto los soportes metálicos como sus herramientas**, qué vinilos del pack usar (o recortar individualmente con tijera) y qué **nuevos vinilos a medida** encargar o cortar más adelante para otras herramientas que tenga.
- **Función de las coordenadas `(panel_id, x_mm, y_mm)` de `config.json`:** Sirven exclusivamente para renderizar una **Propuesta Orientativa de Distribución a escala `1:1`** realista, equilibrada y sin solapes en la vista previa (`plano_general_4_paneles`) y en el esquema general del manual. Tanto en la vista previa como en el manual debe indicarse explícitamente que dicha distribución es **orientativa / a modo de ejemplo**.

### 1.2 Criterios geométricos aplicados al ejemplo orientativo y al diseño modular de vinilos
1. **Equilibrio visual del ejemplo `1:1` (`397 × 800 × 16 mm` por panel, juntas de `10 mm`, esquinas de `52 × 52 mm` reservadas para tapatornillos):**
   - En el plano de ejemplo: **Panel 1** muestra sierra de arco arriba, portadestornilladores PARFCO al centro y caja MoKo con su vinilo decorativo abajo; **Panel 2** muestra el rótulo preinstalado **`EL TALLER DE CARLOS`** arriba y 6 herramientas manuales debajo; **Panel 3** muestra el soporte de taladros Yeabett arriba, barra magnética de brocas al centro y pistola de silicona abajo; **Panel 4** muestra barra de llaves fijas, barra de llaves Allen y zona libre de ampliación para futuros vinilos.
2. **Modularidad real en conjuntos múltiples (`04`, `12`, `14`, `15`):**
   - Los conjuntos para barras/soportes (`04_leyenda_destornilladores`, `12_etiquetas_brocas`, `14_juego_llaves_fijas`, `15_juego_llaves_allen`) se maquetan con ancho total **`288,0 mm` (`<= 290 mm`)**, pero **sin unir todos los bloques mediante una barra continua indivisible**: cada sub-bloque (`METAL` / `MADERA` / `HORMIGÓN`, cada tipo de punta `PLANO` / `PH1`..., o cada llave fija emparejada con su número `8`, `10`, `12`, `13`, `14`, `17`) debe tener **`>= 6–8 mm` de separación limpia** respecto al vecino. Así Carlos tiene **doble opción**: pegarlo todo de una vez como tira alineada sobre una barra de 30/35 cm, **o cortar con tijera** etiquetas/llaves sueltas para reordenarlas, separarlas más o descartar calibres que no use.
3. **Arquitectura extensible para futuros vinilos:**
   - `src/tool_silhouettes.py` debe estructurarse como un registro modular limpio (`SILHOUETTE_BUILDERS[item_id]`) para que añadir nuevas herramientas personalizadas en el futuro (cuando Carlos canjee su *Vale por siluetas a medida*) requiera únicamente añadir una función y una entrada en `config.json`.
4. **Rotación automática 90° en Cricut para piezas de `310–340 mm`:**
   - Las piezas cuyo ancho supera los `290 mm` (`01_cabecera_el_taller_de`, `02_cabecera_carlos`, `03_sierra_de_arco`, `04_leyenda_destornilladores`, `13_pistola_silicona`) tienen altura `<= 152 mm`, por lo que en las hojas de corte Cricut se rotan **90°** a lo largo del avance del rollo (`1520 mm`).

---

## 2. Pipeline Técnico Vectorial (Sin Paquetes Python Externos)

### 2.1 Parametrización Dinámica Obligatoria
Todos los scripts en `src/` deben leer `config.json` en tiempo de ejecución:
- Si cambia `parameterized_accessories.moko_magnetic_box.width_mm` o `height_mm`:
  - `topper_w = width_mm + 2 * topper_side_extension_mm`
  - `topper_h = topper_protrusion_above_mm + topper_overlap_behind_box_mm`
  - `hw_moko_box.x_mm = (panel_width - width_mm) / 2.0`
  - `05_fondo_caja_moko.x_mm = (panel_width - topper_w) / 2.0`
  - `05_fondo_caja_moko.y_mm = hw_moko_box.y_mm - topper_protrusion_above_mm`
  - Tanto el SVG individual `05_fondo_caja_moko.svg` como la hoja de anidado, la vista previa y los planos del manual deben reflejar la nueva medida automáticamente.
- Si cambia `parameterized_accessories.yeabett_drill_holder`:
  - Recalcular `x_mm = (panel_width - width_mm) / 2.0`, `y_mm = top_clearance_mm` y las coordenadas de los 4 agujeros pasantes `mounting_holes_rel_mm` en los planos de taladrado del manual.

### 2.2 Doble Salida SVG (`svg_editable/` vs. `svg_cricut/`)

#### A. `output/svg_editable/<filename>.svg` (Para ArtCraft / Illustrator / Inkscape)
- Raíz SVG estricta en milímetros:
  ```xml
  <svg xmlns="http://www.w3.org/2000/svg" width="{W:.2f}mm" height="{H:.2f}mm" viewBox="0 0 {W:.2f} {H:.2f}">
  ```
- Fondo **100% transparente** (NO incluir rectángulos de fondo oscuros en los archivos de recorte).
- Agrupación semántica limpia con `<g id="layer_silhouette">`, `<g id="layer_labels">`, etc.
- Textos como etiquetas `<text>` editables usando `font-family="DIN Condensed"` y `font-weight="bold"`.
- Geometría de herramientas construida directamente mediante **contornos cerrados rellenos (`<path fill="..." fill-rule="evenodd" stroke="none" d="..."/>`)** donde los huecos interiores (ojos de tijera, hueco del mango de sierra, boca de llave, letras caladas en pastillas) son sub-trazos del mismo `d` con `fill-rule="evenodd"`. **Prohibido** usar trazos `stroke-width` para simular grosores o superponer formas blancas/grises para «tapar» huecos (en Cricut un objeto encima de otro produce doble corte destructivo).

#### B. `output/svg_cricut/<filename>.svg` (Para Cricut Design Space — Soporte Multicolor)
- Convertir cada SVG editable en un SVG puro de corte mediante `/opt/homebrew/bin/rsvg-convert -f svg`:
  1. Pasar el SVG editable por `rsvg-convert -f svg`. Pango/Cairo convierte todos los elementos `<text font-family="DIN Condensed">` en curvas Bézier cúbicas exactas (`<path d="M ... C ... Z"/>`) en unidades `px` a `96 DPI` (`1 mm = 96 / 25.4 px`).
  2. Parsear el XML resultante con `xml.etree.ElementTree`, escalar todas las coordenadas numéricas de los atributos `d` de cada `<path>` multiplicando por **`25.4 / 96.0`** (redondeando a 3 decimales), eliminar cualquier nodo `<defs>`, `<clipPath>`, `<rect>` vacío o atributo innecesario, y **preservar el color real de cada `<path>`** mapeando el `fill="rgb(r%, g%, b%)"` emitido por Cairo al color hexadecimal más cercano de la paleta oficial (`#D62828` Rojo Mate, `#F4F4F0` Blanco Mate o `#F4B41A` Amarillo Maíz Mate), con `stroke="none"`, restaurando en la raíz:
     ```xml
     <svg xmlns="http://www.w3.org/2000/svg" width="{W:.2f}mm" height="{H:.2f}mm" viewBox="0 0 {W:.2f} {H:.2f}">
     ```
  3. **Agrupación por color para Cricut:** Dentro de cada pieza individual, agrupar los `<path>` por color bajo `<g id="{item_id}_{color_slug}">` (por ejemplo `<g id="03_sierra_de_arco_yellow">` y `<g id="03_sierra_de_arco_white">`). Así Cricut Design Space separa automáticamente cada color en su rollo correspondiente al importar la pieza individual.
  4. **Regla de cero solapes destructivos:** Dos `<path>` del **mismo color** jamás pueden solaparse físicamente (0 píxeles de intersección). El único solape permitido entre **distintos colores** es el vinilo multicapa explícito (`layered_multicolor: true`) de **`13_pistola_silicona`**, donde la palabra roja **`SILICONA`** se pega directamente encima del cartucho macizo amarillo.

---

## 3. Sistema Tricolor Industrial y Especificación de las 16 Piezas Vectoriales

### 3.1 Lógica cromática en los 3 rollos Smart Vinyl (Amarillo Maíz, Blanco y Rojo)
Para aprovechar los **3 rollos de `33 × 152 cm`** y dotar al panel de una codificación visual profesional e intuitiva:
- **Amarillo Maíz Mate (`#F4B41A`):** Siluetas de todas las herramientas + etiqueta de brocas **`MADERA`** + puntas **`PLANO`** y **`TORX`**.
- **Blanco Mate (`#F4F4F0`):** Cabecera **`CARLOS`** + **todos los nombres y calibres sobre melamina oscura** (**`SIERRA`**, **`5M`**, **`18`**, **`9`**, **`6-7 · 8-9 · 10-11 · 12-13 · 14-15`**, **`ALLEN`**) + etiqueta de brocas **`METAL`** + puntas **`PZ1`** y **`PZ2`**.
- **Rojo Mate (`#D62828`):** Cabecera **`EL TALLER DE`** + rótulo **`SILICONA`** pegado directamente sobre el cartucho amarillo de la pistola + etiqueta de brocas **`HORMIGÓN`** + puntas **`PH1`** y **`PH2`**.

Reglas obligatorias de *weeding* (pelado fácil en vinilo mate):
- **Altura mínima de letras/números:** **`13,0 mm`** (preferible `14–18 mm` en etiquetas secundarias).
- **Grosor mínimo de puente de vinilo o calado interior:** **`>= 2,2 mm`**.
- **Esquinas exteriores:** Ligeros chaflanes o radios técnicos (`1,5–2,5 mm`).

### 3.2 Catálogo Detallado de las 16 Piezas (respetando posiciones y tamaños actuales en `config.json`)
1. **`01_cabecera_el_taller_de.svg` (`340 × 32 mm`, Rojo `#D62828`):** **`EL TALLER DE`** + barras laterales biseladas.
2. **`02_cabecera_carlos.svg` (`340 × 88 mm`, Blanco `#F4F4F0`):** **`CARLOS`** a ancho completo.
3. **`03_sierra_de_arco.svg` (`125 × 325 mm` vertical):** Silueta de sierra en **Amarillo `#F4B41A`** + palabra **`SIERRA`** (`15,5 mm` alto) centrada en el hueco del arco en **Blanco `#F4F4F0`**.
4. **`04_leyenda_destornilladores.svg` (`330 × 40 mm` — Código Tricolor de Puntas):**
   - 6 bloques modulares independientes (icono geométrico superior + texto inferior de `~14,3 mm`), coloreados según `tip_specs` en `config.json`:
     - **`PLANO`** (icono `—` + texto): **Amarillo `#F4B41A`**
     - **`PH1`** y **`PH2`** (iconos `+` + textos): **Rojo `#D62828`**
     - **`PZ1`** y **`PZ2`** (iconos `*` + textos): **Blanco `#F4F4F0`** *(evita confundir nunca más Phillips rojo con Pozidriv blanco)*
     - **`TORX`** (icono estrella 6 puntas + texto): **Amarillo `#F4B41A`**
5. **`05_fondo_caja_moko.svg` (`137 × 86 mm` dinámicos desde `config.json`, Amarillo `#F4B41A`):** Topes laterales de enrase + lápiz de carpintero, rotulador grueso, regla graduada y escuadra emergiendo.
6. **`06_llave_inglesa.svg` (`58 × 200 mm`, Amarillo `#F4B41A`):** Silueta vertical realista de llave inglesa de `200 mm`.
7. **`07_alicates_universales.svg` (`56 × 180 mm`, Amarillo `#F4B41A`):** Silueta vertical de alicates universales de `180 mm`.
8. **`08_tijeras_electricista.svg` (`56 × 140 mm`, Amarillo `#F4B41A`):** Tijera corta de electricista cerrada boca abajo.
9. **`09_cuter_grande.svg` (`160 × 36 mm` horizontal):** Silueta + hoja segmentada en **Amarillo `#F4B41A`** + calibre **`18`** en **Blanco `#F4F4F0`**.
10. **`10_cuter_pequeno.svg` (`132 × 22 mm` horizontal):** Silueta estilizada + hoja en **Amarillo `#F4B41A`** + calibre **`9`** en **Blanco `#F4F4F0`**.
11. **`11_flexometro.svg` (`82 × 78 mm`):** Carcasa con ventana central calada, botón de freno y uña en **Amarillo `#F4B41A`** + rótulo **`5M`** dentro de la ventana oscura en **Blanco `#F4F4F0`**.
12. **`12_etiquetas_brocas.svg` (`276 × 28 mm` — Código Tricolor por Material):**
    - 3 bloques independientes separados `>= 12 mm` (texto `16,2 mm` + corchete individual inferior), coloreados según `category_specs`:
      - **`METAL`** + su corchete: **Blanco `#F4F4F0`** *(acero)*
      - **`MADERA`** + su corchete: **Amarillo `#F4B41A`** *(madera)*
      - **`HORMIGÓN`** + su corchete: **Rojo `#D62828`** *(ladrillo/percutor)*
13. **`13_pistola_silicona.svg` (`118 × 250 mm` vertical colgando — Rótulo SOBRE la silueta):**
    - **Cambio geométrico obligatorio:** Eliminar el texto lateral externo y la barra lateral izquierda que estaban fuera de la pistola. Mantener el eje central de la cuna y la boquilla exactamente en **`x_local = 86,0 mm`** (para que siga coincidiendo al milímetro con el imán estabilizador `mag_stab_silicona` en `cx = 282,0 mm` del Panel 1).
    - Ensanchar ligeramente la ventana de la cuna (`x = 68,5..103,5`, ancho `35,0 mm`) y el **cartucho macizo amarillo** interior (`x = 73,5..98,5`, ancho `25,0 mm`, `y = 73,5..180,5`) en **Amarillo `#F4B41A`**.
    - Colocar la palabra **`SILICONA`** (`cap_h = 14,5 mm`, rotada `-90°`) en **Rojo `#D62828`** **centrada directamente ENCIMA del cartucho amarillo (`cx = 86,0, cy = 127,0`)**, dejando `~5 mm` de margen amarillo limpio a cada lado de las letras rojas (efecto real de tubo de sellador de alta visibilidad; el cartucho se corta liso en `corte_amarillo_maiz.svg` y `SILICONA` se corta en `corte_rojo.svg` para pegarse encima).
14. **`14_juego_llaves_fijas.svg` (`198 × 222 mm`):** 5 siluetas progresivas de llaves fijas en **Amarillo `#F4B41A`** + fila superior de 5 calibres (**`6-7` · `8-9` · `10-11` · `12-13` · `14-15`**, `13,5 mm` alto) en **Blanco `#F4F4F0`**.
15. **`15_juego_llaves_allen.svg` (`68 × 178 mm`):** Estuche plegable con 5 llaves Allen en «L» en **Amarillo `#F4B41A`** + palabra superior **`ALLEN`** (`14,8 mm` alto) en **Blanco `#F4F4F0`**.
16. **`16_martillo.svg` (`100 × 300 mm`, Amarillo `#F4B41A`):** Silueta vertical de martillo de taller.

---

## 4. Hojas de Anidado (*Nesting*) Tricolor y Escala Exacta en Cricut Design Space

`layout_and_nesting.py` debe descomponer automáticamente las 16 piezas **por color de vinilo** en sub-piezas ajustadas a su *bounding box* real (*tight bbox*) y empaquetarlas en las 3 hojas Smart Vinyl (`ancho <= 290,0 mm`, `largo <= 1420,0 mm`, canales rectos de tijera `>= 10,0 mm`):

1. **Agrupación inteligente de sub-piezas del mismo color dentro de un mismo ítem:**
   - Si dentro de una pieza hay varios elementos del mismo color cuya distancia horizontal/vertical es **`<= 45,0 mm`**, mantenerlos unidos como **una sola sub-pieza pre-espaciada** (así `PH1 + PH2` en rojo se cortan y transfieren juntos con su separación exacta; `PZ1 + PZ2` en blanco van juntos; y la tira `6-7  8-9  10-11  12-13  14-15` en blanco va junta en una sola tira de `~185 × 14 mm`).
   - Si dos bloques del mismo color dentro de una pieza están separados **`> 45,0 mm`** (como `PLANO` en un extremo y `TORX` en el otro extremo de `04_leyenda_destornilladores`, separados por `> 200 mm`), **dividirlos en 2 sub-piezas compactas independientes** (`04_plano` y `04_torx`) para no desperdiciar un hueco vacío de 20 cm en el rollo amarillo.
   - Normalizar cada sub-pieza a su *tight bounding box* `(0, 0) .. (tight_w, tight_h)` antes de anidar. Si `tight_w > 290,0 mm`, rotar 90°.
2. **Recorte exacto al *Tight Bounding Box* global en `corte_rojo.svg`, `corte_blanco.svg` y `corte_amarillo_maiz.svg` *(Corrección Crítica Cricut Design Space)*:**
   - **Por qué:** Al no tener rectángulo de fondo, Cricut Design Space ignora márgenes vacíos del `viewBox` y muestra en su barra superior de tamaño exclusivamente el **ancho × alto exacto de los trazos vectoriales (`min_x..max_x`, `min_y..max_y`)**.
   - **Regla obligatoria:** Una vez empaquetadas las sub-piezas de una hoja `corte_*.svg`, calcular el *tight bbox* global `(gx0, gy0, gx1, gy1)` de todos sus `<path>`, trasladar todos los `<path>` por `(-gx0, -gy0)` para que toquen exactamente `0..tight_W` y `0..tight_H` (`tight_W <= 290,0 mm`), y fijar `width="{tight_W:.2f}mm" height="{tight_H:.2f}mm" viewBox="0 0 {tight_W:.2f} {tight_H:.2f}"`.
   - En `output/svg_cricut/README_CRICUT.md`, mostrar la columna **`Medida exacta en Cricut Design Space (cm)`** calculada a partir del *tight bbox* real de los `<path>` tanto para las 3 hojas `corte_*.svg` como para las 16 piezas individuales, de modo que coincida **a `0,01 cm`** con lo que muestra la barra de Cricut al subir el archivo.
3. **Contenido esperado de las 3 hojas:**
   - **`corte_rojo.svg`:** `01_cabecera_el_taller_de` (rotada 90°) + `04` (`PH1 · PH2`) + `12` (`HORMIGÓN`) + `13` (`SILICONA`).
   - **`corte_blanco.svg`:** `02_cabecera_carlos` (rotada 90°) + `03` (`SIERRA`) + `04` (`PZ1 · PZ2`) + `09` (`18`) + `10` (`9`) + `11` (`5M`) + `12` (`METAL`) + `14` (`6-7..14-15`) + `15` (`ALLEN`).
   - **`corte_amarillo_maiz.svg`:** Todas las siluetas amarillas de herramientas + `04` (`PLANO` y `TORX` como 2 sub-piezas compactas) + `12` (`MADERA`).
   - **Prohibido** incluir bordes o líneas guía en `corte_*.svg`.

---

## 5. Vista Previa Visual para Revisión (`output/preview/`)

Antes de pasar al PDF definitivo, `preview_generator.py` generará:
1. **`output/preview/plano_general_4_paneles.svg`** y **`plano_general_4_paneles.png`** (vía `rsvg-convert -w 2400`):
   - Titulado visiblemente **`PROPUESTA ORIENTATIVA DE DISTRIBUCIÓN — ESCALA 1:1 (161,8 × 80,0 cm)`** con subtítulo aclarando que soportes y vinilos son de colocación 100% libre.
   - Representación fiel a escala `1:1` de los **4 tableros Gris Gu (`#2B2E31`)** de `397 × 800 mm` separados `10 mm` (`1618 × 800 mm` totales) sobre fondo claro de pared con cotas exteriores e interiores, los 16 tapatornillos en las esquinas (`30 mm`), los accesorios metálicos negros semitransparentes/acotados (PARFCO, MoKo, Yeabett, 3 barras magnéticas) y las siluetas de vinilo de ejemplo en sus colores reales (rojo, blanco y amarillo maíz).
2. **`output/preview/catalogo_siluetas.svg`** y **`catalogo_siluetas.png`**:
   - Mosaico sobre tarjetas color Gris Gu mostrando las **16 piezas individuales** en sus **colores reales (Amarillo Maíz, Blanco y Rojo)** con su nombre, archivo y dimensiones reales en `mm`.
3. **`output/preview/nesting_cricut_preview.svg`** y **`nesting_cricut_preview.png`**:
   - Esquema visual de los **3 rollos Smart Vinyl (`330 × 1520 mm`)** mostrando todas las sub-piezas anidadas en `corte_rojo.svg`, `corte_blanco.svg` y `corte_amarillo_maiz.svg`, los *bounding boxes* de corte con tijera y el vinilo sobrante. **Nota visual obligatoria:** colocar las pastillas identificadoras (`01`, `12`, `04_ph`, etc.) **sin tapar ninguna letra ni tilde** (p. ej. que la etiqueta de `12` no tape la tilde de `HORMIGÓN`).
4. **`output/preview/preview_taller_carlos.html`**:
   - Panel HTML autocontenido con diseño industrial limpio que incrusta los SVGs a resolución infinita (con *zoom*, conmutador para mostrar/ocultar los accesorios físicos encima de los vinilos para ver cómo asoma el fondo de la caja MoKo y cómo quedan las sombras bajo las barras magnéticas, y tabla resumen de medidas de `config.json`).

---

## 6. Especificación del Manual en LaTeX (`manual/el_taller_de_carlos_manual.tex`)

Compilado con **`/opt/homebrew/bin/xelatex`** hacia **`output/manual/EL_TALLER_DE_CARLOS_Manual.pdf`** (formato A4 vertical, márgenes `16 mm` izq/der, `18 mm` sup/inf).

### 6.1 Identidad Visual Editorial
- **Tipografías (`fontspec`):**
  - Títulos, numeración de pasos y etiquetas: `DIN Condensed` (Bold, mayúsculas con *tracking* industrial).
  - Texto general y tablas: `Helvetica Neue` (`10 pt`, interlineado cómodo, alta legibilidad en taller).
- **Paleta de impresión inteligente:**
  - Cabeceras, cintillos laterales y bloques destacados en **Gris Antracita `#2B2E31`** con acentos en **Amarillo Maíz `#F4B41A`** y **Rojo Taller `#D62828`**, manteniendo el fondo general de página en blanco/gris técnico muy suave (`#F7F8F9` en cajas `tcolorbox`) para que pueda imprimirse tanto en copistería como en impresora láser/tinta doméstica con acabado nítido de manual industrial profesional (estilo Bosch Professional / Festool / IKEA Pro).
- **Cajas de aviso (`tcolorbox`):**
  - `alertaRoja`: Borde izquierdo `4 pt` `#D62828`, fondo `#FDF2F2`, icono vectorial de advertencia — reservada para peligros críticos (p. ej. **NO usar los tornillos largos originales en melamina de 16 mm** o margen lateral de **3,5 mm** del soporte de taladros).
  - `trucoTaller`: Borde izquierdo `4 pt` `#F4B41A`, fondo `#FFFBEB` — trucos prácticos de carpintería/montaje.

### 6.2 Diagramas Técnicos Vectoriales Embebidos (`manual/figures/*.pdf`)
`manual_diagrams.py` generará SVGs técnicos acotados desde `config.json` y los convertirá a PDF vectorial con `rsvg-convert -f pdf`:
1. `fig_01_plano_general.pdf`: Alzado general acotado de los 4 paneles (`161,8 × 80 cm`, juntas de `10 mm`) rotulado expresamente como **«EJEMPLO ORIENTATIVO DE DISTRIBUCIÓN (CONFIGURACIÓN 100% LIBRE)»**.
2. `fig_02_cotas_taladrado.pdf`: Plano de taladrado de los 4 tableros estándar (`39,7 × 80 cm` → 4 taladros de esquina Ø 6 mm a `30 mm` de cada borde) junto con el plano técnico de montaje de la **rejilla de 4 taladros Yeabett (`39 × 4,5 cm`, fondo `19 cm`, 4 colisos en línea: exteriores a `35,5 cm` + 2 centrados)** en el panel que Carlos elija (mostrando el margen lateral crítico de **`3,5 mm`** por lado y el truco de montaje arriba del todo en `y = 14 mm`, donde los **2 propios tirafondos largos de pared `5×60/70`** pasan por los colisos exteriores sujetando rejilla y tablero directos al muro + **2 tornillos pasantes M5/M6** en los colisos centrales para máxima fuerza, o bien los 4 pasantes si se monta en otra altura). Incluye viñeta del método «sándwich» con cinta de carrocero + madera mártir debajo.
3. `fig_03_montaje_mesa_secciones.pdf`: Secciones transversales a escala del espesor de **`16 mm`**:
   - **(A) Correcto vs. Incorrecto en barras/PARFCO:** Tirafondo corto `3,5×15 / 4×16 mm` quedando dentro de los `16 mm` vs. tornillo largo original reventando la cara vista/trasera (cruz roja).
   - **(B) Tornillo pasante Soporte Taladros:** Cabeza M5/M6 + soporte metálico + tablero `16 mm` + arandela de ala ancha + tuerca trasera (sobresaliendo ~`5 mm` por detrás).
   - **(C) Caja magnética MoKo (Opción A desmontable vs. Opción B fija):** 2 imanes de neodimio zalati avellanados atornillados a la melamina + fondo de vinilo amarillo asomando por arriba vs. cinta de doble cara extrafuerte.
4. `fig_04_colgado_pared_separadores.pdf`: Detalle en sección del anclaje a pared (Taco Fischer DuoPower `8×40` + **separador trasero de `6–8 mm`** entre muro y tablero que deja espacio libre a las tuercas traseras del soporte de taladros + tirafondo `5×60/70` + tapatornillos antracita) y uso de los **separadores de junta de `10 mm`** entre tableros contiguos.

### 6.3 Estructura Página por Página (9 Secciones Obligatorias)
1. **Página 1 — Portada Industrial de Regalo:**
   - Banda superior e insignia técnica `MODULAR WORKSHOP SYSTEM · ESCALA 1:1 · 161,8 × 80 CM`.
   - Rótulo protagonista **`EL TALLER DE`** (rojo) / **`CARLOS`** (blanco sobre bloque antracita Gris Gu).
   - Subtítulo *«Manual de Montaje e Instalación»* + nota cercana de bienvenida al nuevo garaje (tono cálido y cómplice de regalo, sin perder estética de producto comercial top) + ficha técnica rápida del sistema.
2. **Página 2 — Sección 1: Qué incluye tu kit (Checklist por Bolsitas) + Sección 2: Herramientas necesarias de casa:**
   - Tabla/tarjetas codificadas de **`BOLSA A`**, **`BOLSA B`**, **`BOLSA C`**, **`BOLSA D`** (con aviso resaltado), **`BOLSA E`**, **`SOBRE VINILOS`** + los 4 tableros Gris Gu y los 4 accesorios principales (3 barras magnéticas, PARFCO, Yeabett, MoKo).
   - Checklist con casillas `[ ]` de las **herramientas domésticas** que Carlos debe preparar antes de empezar (taladro, broca madera 5,5–6 mm + guía fina 2,5–3 mm, broca pared 8 mm, nivel de burbuja, flexómetro, lápiz, atornillador, llave M5/M6, cinta de carrocero y retal de madera/cartón).
3. **Página 3 — Sección 3: Plano General a Escala — Ejemplo Orientativo (`161,8 × 80 cm`):**
   - Figura `fig_01_plano_general.pdf` a ancho completo.
   - **Recuadro destacado obligatorio (`trucoTaller`):** Dejar clarísimo que **este plano es únicamente una sugerencia visual de inspiración**. Salvo el rótulo **`EL TALLER DE CARLOS`** (que ya viene preinstalado en uno de los tableros, pudiendo incluso elegir en qué posición de los 4 paneles colocar ese tablero), **todos los paneles vienen sin agujeros** para que Carlos coloque el soporte de taladros, las 3 barras magnéticas, el portadestornilladores, la caja MoKo y sus herramientas **donde y como prefiera**. Explicar también que los vinilos amarillos incluidos son un **pack inicial de ejemplo** (recortables por piezas sueltas) y que podrá ampliar el panel con nuevos vinilos personalizados para sus propias herramientas.
4. **Página 4 — Sección 4 (Paso 1): Diseño de tu Distribución y Taladrado de los Paneles (¡Van sin agujeros!):**
   - Breve paso previo («Paso 0 / Antes de taladrar»): extender los 4 tableros sobre una mesa o el suelo con `1 cm` de separación y **presentar encima los soportes y herramientas reales de Carlos** hasta dar con su distribución favorita.
   - Figura `fig_02_cotas_taladrado.pdf`.
   - Instrucciones paso a paso para marcar y taladrar los **16 agujeros de esquina** comunes a los 4 tableros (a `2,5–3 cm` [`30 mm`] de cada canto).
   - Cuadro `trucoTaller`: *Cómo taladrar melamina sin desconcharla* (cinta de carrocero en entrada y salida, retal mártir apretado debajo, broca de madera con punta centradora, **sin percutor**).
   - Subsección crítica: **Marcado y taladrado de la Rejilla de 4 Taladros Yeabett (`39 × 4,5 cm`, fondo `19 cm`, 4 colisos en línea con exteriores a `35,5 cm` + 2 centrados)** en el panel que haya elegido: avisar del margen lateral muy ajustado (**~`3,5 mm` por lado**), usar la propia pletina metálica como plantilla, hacer primero agujero guía fino (`2,5–3 mm`) y luego los pasantes (`5,5–6 mm`). **Truco recomendado al montarla arriba del todo (`y = 14 mm`):** hacer coincidir los **2 tirafondos largos de pared (`Bolsa A`, tacos Fischer `8×40`)** con los **2 colisos exteriores a `35,5 cm`** para que el mismo tornillo agarre rejilla y tablero directamente a la pared, y reforzar los **2 colisos centrales** con 2 tornillos pasantes M5/M6 + arandela trasera (`Bolsa C`) (si no coincidieran o la coloca en otra posición, usar los 4 pasantes M5/M6 y/o avellanar a ras los tornillos superiores tras la pletina).
5. **Página 5 — Sección 5 (Paso 2): Montaje de Soportes en Mesa (Antes de Colgar):**
   - Figura `fig_03_montaje_mesa_secciones.pdf`.
   - **2.1 Rejilla de taladros (en el panel elegido):** Si va arriba del todo (`y = 14 mm`), pre-montar los **2 tornillos pasantes M5×25 (o M6) + arandela de ala ancha + tuerca (`Bolsa C`)** en los **2 colisos centrales** y dejar libres los **2 colisos exteriores (`35,5 cm`)** para pasar por ellos los tirafondos largos de pared (`Bolsa A`) en el Paso 3 (sujetando rejilla y tablero directos al muro). Si se monta en otra zona independiente de la pared, fijar los 4 colisos con los 4 tornillos pasantes de la `Bolsa C`.
   - **2.2 Barras magnéticas (`30 cm`) y Portadestornilladores PARFCO (`35 cm`):** **`alertaRoja` MUY DESTACADA** ordenando usar **EXCLUSIVAMENTE los tirafondos cortos de `15–16 mm` de la `Bolsa D`** (en la posición y panel que Carlos decida) y descartar los tornillos largos de las cajas originales porque atravesarían los `16 mm` del tablero. Nota práctica: si desea usar los vinilos de llaves debajo de una barra magnética, presentar/pegar el vinilo antes de atornillar la barra.
   - **2.3 Caja magnética MoKo (ubicación libre):** Si desea usar el vinilo decorativo superior de lápices/regla, pegarlo primero donde vaya a ir la caja y elegir entre **Opción A (Recomendada — Desmontable):** atornillar 2 imanes redondos de neodimio zalati avellanados (`Bolsa D`) al tablero para quitar y llevarse la caja cuando quiera; u **Opción B (Fija):** pegarla con la cinta de doble cara extrafuerte (`Bolsa E`). Mencionar uso opcional del adhesivo de montaje polímero y los **10 imanes zalati sobrantes** en cualquier rincón de los paneles.
6. **Página 6 — Sección 6 (Paso 3): Colgado y Nivelación en la Pared:**
   - Figura `fig_04_colgado_pared_separadores.pdf`.
   - Empezar por un extremo (nivelando perfectamente el primer panel con nivel de burbuja), marcar pared a través de los 4 agujeros, taladrar pared con broca **Ø 8 mm** e insertar tacos **Fischer DuoPower 8×40** (`Bolsa A`).
   - **Truco clave de los separadores traseros (`Bolsa B`):** Cómo intercalar las 16 tuercas M8/M10 o arandelas gruesas (`6–8 mm`) detrás de cada esquina al pasar el tirafondo de `5×60/70 mm` para separar los 4 tableros de la pared en el mismo plano y que las tuercas traseras del soporte de taladros no rocen el muro.
   - Uso de los **separadores de junta de `10 mm` (`Bolsa B`)** entre tableros contiguos para clavar `1,0 cm` exacto sin medir, y colocación final de los **16 tapatornillos** antracita.
7. **Página 7 — Sección 7 (Paso 4): Vinilos Tricolor de Ejemplo, Ganchos y Futuras Ampliaciones:**
   - Explicar con tono cercano que el **`SOBRE VINILOS`** incluye un **pack tricolor listo para usar** (siluetas en **Amarillo Maíz**, nombres y calibres en **Blanco**, rótulo **`SILICONA`** en **Rojo** para pegar directamente sobre el cartucho amarillo de la pistola, y código de **3 colores** para distinguir de un vistazo las brocas **`METAL` [blanco] / `MADERA` [amarillo] / `HORMIGÓN` [rojo]** y las puntas de destornillador **`PLANO` / `PH` [rojo] / `PZ` [blanco] / `TORX`**). Carlos puede usar los que coincidan con sus herramientas donde quiera, recortar calibres o etiquetas sueltas con tijera, y usar el **Vale de la última página** para pedir siluetas nuevas a medida.
   - Instrucciones de pegado: limpiar polvo/grasa de la melamina Gris Gu con alcohol o paño seco, presentar primero la herramienta real, aplicar el vinilo **frotando con firmeza** para que agarre en la textura mate de la melamina, y atornillar las alcayatas cortas o ganchos en «U»/«L» (`Bolsa E`).
   - **Cuadro `trucoTaller` obligatorio (Imanes estabilizadores anti-balanceo — `Bolsa D`):** Explicar que al colgar herramientas largas en vertical como la **sierra de arco** o la **pistola de silicona** (que además también puede colgarse directamente en una ranura del soporte de taladros), atornillar un pequeño **imán redondo de neodimio zalati (`Bolsa D`)** a la altura de la hoja/punta de la sierra o de la cuna metálica de la pistola la mantiene pegada al tablero sin balancearse. Indicar igualmente que los **cúters** se sujetan cómodamente en horizontal con dos alcayatas cada uno, las **tijeras de electricista** cerradas boca abajo, las **llaves Allen** en su estuche plegable magnético junto a las 5 llaves fijas (`6-7` a `14-15`), y la **caja MoKo** a un lado de un tablero para aprovechar el otro lado con herramientas compactas.
8. **Página 8 — Anexo Recortable 1 (Para el Organizador del Regalo): Etiquetas de Bolsitas:**
   - Cuadrícula con líneas discontinuas de corte (`✂`) con **6 etiquetas de diseño industrial** (`BOLSA A`, `BOLSA B`, `BOLSA C`, `BOLSA D` [con banda roja `MÁX. 16 MM`], `BOLSA E`, `SOBRE VINILOS`), listas para imprimir en A4, recortar y pegar/grapar en cada bolsita del kit.
9. **Página 9 — Anexo Recortable 2 (Para Carlos): Tarjetón «VALE POR SILUETAS A MEDIDA»:**
   - Diseño tipo cupón/placa metálica industrial con marco troquelado (`✂`), iconos de herramientas y texto cercano:
     - Título: **`VALE OFICIAL · AMPLIACIÓN EL TALLER DE CARLOS`** — **«SILUETAS DE VINILO A MEDIDA (EDICIÓN ILIMITADA AMIGO INVISIBLE)»**.
     - Instrucciones en 3 pasos sencillos para Carlos: *(1) Coloca tu herramienta nueva sobre una hoja o mesa junto a un metro/regla, (2) Haz una foto cenital desde arriba y anota largo × ancho, (3) Mándamela por WhatsApp y te entrego el vinilo en Amarillo Maíz Mate cortado a escala 1:1 para tu zona de ampliación.*

---

## 7. Suite de Verificación Automática (`src/verify_outputs.py`)

El Agente Ejecutor debe programar y ejecutar `src/verify_outputs.py` con las siguientes aserciones bloqueantes (`exit code != 0` si falla cualquiera):

### Validaciones Fase 1 (`--phase 1`)
1. **Existencia completa:** Existen las 16 piezas en `output/svg_editable/` y las 16 piezas + 3 hojas `corte_rojo.svg`, `corte_blanco.svg`, `corte_amarillo_maiz.svg` + `README_CRICUT.md` en `output/svg_cricut/`, más HTML y 3 PNGs en `output/preview/`.
2. **Escala física 1:1 y coincidencia exacta con Cricut Design Space:**
   - Cada SVG individual tiene atributos `width` y `height` en `mm` que coinciden (`±0,2 mm`) con `config.json`.
   - En las 3 hojas `corte_rojo.svg`, `corte_blanco.svg` y `corte_amarillo_maiz.svg`, el *tight bounding box* `(gx0, gy0, gx1, gy1)` de sus `<path>` empieza en `(0, 0)` (`±0,05 mm`) y coincide con `width` y `height` de la raíz SVG (`±0,1 mm`), garantizando escala `1:1` exacta al importar en Cricut Design Space.
3. **Pureza Cricut y separación Tricolor:**
   - Ningún archivo dentro de `output/svg_cricut/` contiene etiquetas `<text>`, `<tspan>`, `<image>`, `<mask>`, `<clipPath>`, ni trazos `stroke` activos.
   - `corte_rojo.svg` contiene al menos 4 grupos anidados (`01`, `PH1/PH2`, `HORMIGÓN`, `SILICONA`); `corte_blanco.svg` contiene al menos 9 grupos anidados (`02`, `SIERRA`, `PZ1/PZ2`, `18`, `9`, `5M`, `METAL`, `6-7..14-15`, `ALLEN`); `corte_amarillo_maiz.svg` contiene todas las siluetas amarillas + `PLANO`, `TORX` y `MADERA`.
4. **Límites de máquina Cricut Maker 3:** `corte_rojo.svg`, `corte_blanco.svg` y `corte_amarillo_maiz.svg` tienen `width <= 290.0 mm` y `height <= 1420.0 mm`.
5. **Cero colisiones en paneles, en nesting y a nivel de píxel por color:**
   - En cada uno de los 4 paneles: ningún vinilo ni accesorio invade las 4 zonas de esquina de los tapatornillos (distancia al centro de agujero `(30,30)` >= `18 mm`), ningún elemento se sale de `[0..397] × [0..800]`, y ningún par de vinilos se solapa entre sí.
   - En las **3 hojas** `corte_rojo.svg`, `corte_blanco.svg` y `corte_amarillo_maiz.svg`: ningún par de *bounding boxes* de sub-piezas anidadas se solapa y la holgura mínima entre sub-piezas es `>= 6.0 mm`.
   - Dentro de cada SVG individual en `svg_cricut/`, ningún par de `<path>` del **mismo color** se solapa físicamente.

### Validaciones Fase 2 (`--phase 2`)
1. **Figuras PDF:** Existen las 4 figuras vectoriales `manual/figures/fig_01..fig_04.pdf` con tamaño `> 2 KB`.
2. **Compilación LaTeX limpia:** `output/manual/EL_TALLER_DE_CARLOS_Manual.pdf` existe, el log de `xelatex` no contiene errores (`! `) ni referencias sin resolver (`??`), y el PDF tiene entre `8` y `12` páginas A4.
3. **Renderizado de auditoría visual:** Cada página del PDF se exporta a PNG (`output/manual/page_01.png` ... `page_N.png`) usando `gs -sDEVICE=png16m -r180` para que el Agente Arquitecto pueda inspeccionar visualmente todas las páginas sin puntos ciegos.
4. **Prueba de re-parametrización:** Test unitario temporal en memoria/directorio temporal que cambia `moko_magnetic_box.width_mm` de `125.0` a `145.0` y verifica que `05_fondo_caja_moko` cambia su ancho de `137.0 mm` a `157.0 mm`.

### Validaciones Fase 3 (`--phase 3`)
1. **Paquete estático completo para GitHub Pages / Servidor (`taller.kidux.org`):** Existen en `output/web/` los archivos `index.html`, `styles.css`, `app.js`, `data/catalog_bundle.js`, `data/catalog.json`, `CNAME` (con contenido exacto `taller.kidux.org`), `.nojekyll` y `README_DEPLOY.md`.
2. **Integración de `taller.kidux.org` + QR en el Manual LaTeX:** `manual/el_taller_de_carlos_manual.tex` referencia dinámicamente `project.web_domain` (`taller.kidux.org`) y `project.web_url` (`https://taller.kidux.org`) con código QR vectorial (`\usepackage{qrcode}`), y `output/manual/EL_TALLER_DE_CARLOS_Manual.pdf` recompila limpio manteniendo sus **9 páginas exactas** sin desbordamientos.
3. **Rutas 100% relativas (subpath-safe y dominio propio):** Ningún archivo HTML/CSS/JS usa rutas locales `/Users/...` ni rutas absolutas que rompan subcarpetas; todas las referencias de recursos son relativas (`./...`) para funcionar en `https://taller.kidux.org`, en GitHub Pages o abriendo `index.html` en local (`file://`).
3. **Sincronización dinámica de catálogo (actuales + futuras siluetas):** `data/catalog.json` y `data/catalog_bundle.js` contienen exactamente el 100% de las piezas de `config["vinyl_items"]` (con su SVG vectorial limpio embebido, dimensiones `mm` exactas y estado `preinstalled` / `initial_pack` / `on_demand`), todos los soportes físicos de `hardware_placement` + imanes `zalati`, y un test automático verifica que al inyectar una pieza ficticia `99_herramienta_futura` en memoria el generador web la incluye automáticamente en el catálogo sin tocar código frontend.
4. **Validación sintáctica JS:**Si `/opt/homebrew/bin/node` está disponible (`node --check output/web/app.js` y `node --check output/web/data/catalog_bundle.js`), ambos pasan con `0` errores de sintaxis.

---

## 8. Especificación de Fase 3 — Planificador Web Interactivo 1:1 (`output/web/`)

`src/web_planner_generator.py` generará una aplicación web estática de calidad industrial («**Configurador Interactivo 1:1 · EL TALLER DE CARLOS**») lista para subir directamente a **GitHub Pages** o a cualquier servidor web estático sin backend.

### 8.1 Arquitectura Estática y Extensibilidad Automática de Nuevas Siluetas
- **Cero dependencias de servidor y compatible con `file://` y subcarpetas:**
  - En lugar de depender exclusivamente de `fetch()` (que falla en `file://`) o de rutas absolutas `/...` (que fallan en `github.io/<repo>/`), `web_planner_generator.py` genera `output/web/data/catalog_bundle.js` definiendo `window.TALLER_CATALOG = {...}` (además de guardar `output/web/data/catalog.json` y `output/web/assets/svg/*.svg` como referencia limpia) e incluye un archivo vacío `output/web/.nojekyll`.
- **Aparición automática de futuras siluetas:**
  - Cada vez que se añada una nueva silueta para Carlos en `src/tool_silhouettes.py` + `config.json` (con campo opcional `"is_new": true` o `"include_in_initial_cut": false/true`) y se ejecute `/opt/homebrew/bin/python3 src/build_all.py --all` (o `--phase 3`), la nueva herramienta aparece automáticamente en el cajón lateral de la web con sus curvas vectoriales tricolor exactas a escala `1:1`.
  - Si una pieza modular multicolor/multibloque (`04_leyenda_destornilladores` o `12_etiquetas_brocas`) se compone de etiquetas separables con tijera (`PLANO`, `PH1`, `PH2`, `PZ1`, `PZ2`, `TORX` y `HORMIGÓN`, `MADERA`, `METAL`), el generador exportará **tanto la tira completa como sus sub-bloques individuales** para que Carlos pueda pulsar *«Separar etiquetas individuales»* en la web y colocar cada etiqueta por libre igual que haría con las tijeras.

### 8.2 Lienzo Interactivo 1:1 (`1618 × 800 mm`) y Experiencia de Usuario
1. **Tableros y Geometría Real:**
   - Representación vectorial/HTML5 precisa de los **4 paneles Gris Gu (`#2B2E31`)** de `397 × 800 mm` separados por juntas reales de **`10 mm`**, con los **16 tapatornillos (`Ø 14 mm` a `30 mm` de los cantos)**.
   - Selector para elegir en qué posición (`Panel 1`, `Panel 2`, `Panel 3` o `Panel 4`) colocar el tablero que lleva el rótulo preinstalado **`EL TALLER DE CARLOS`**.
   - Conmutadores de vista en barra superior:
     - **Rejilla milimétrica** (`Sin rejilla` / `1 cm` / `5 cm`) y **Ajuste magnético (*Snap*)** (`1 mm` / `5 mm` / `Libre`).
     - **Modo Rayos X (Ocultar soportes)** para ver las siluetas debajo de las barras magnéticas y de la caja MoKo.
     - **Envolventes de herramientas reales** (muestra en contorno discontinuo sutil el espacio real que ocupan los **4 taladros colgando `18 cm`** bajo la rejilla Yeabett y los **mangos `9,8 cm` arriba / varillas `14,8 cm` abajo** de los 25 destornilladores en el soporte PARFCO, para que Carlos compruebe que nada estorba al meter la mano).
     - **Zoom (`+`, `-`, `Ajustar a pantalla`)** compatible con escritorio y móvil/tablet.
2. **Arrastre Táctil y con Ratón (Pointer Events API):**
   - Implementar interacción fluida mediante `pointerdown` / `pointermove` / `pointerup` (`touch-action: none` sobre el lienzo) para que funcione igual de fino con ratón en PC que con el dedo en iPad o móvil desde el garaje.
   - **Todos los elementos son móviles, añadibles y retirables al cajón lateral:**
     - **Soportes físicos del kit:** Rejilla de 4 taladros Yeabett (`390 × 45 mm`), Portadestornilladores PARFCO (`350 × 42 mm`), las 3 barras magnéticas de `300 × 40 mm` independientes, la caja magnética MoKo (`125 × 120 mm` dinámica desde `config.json`) y hasta **12 imanes redondos de neodimio zalati (`Ø 16 mm`)** colocables como topes anti-balanceo o sujeta-piezas.
     - **Todas las siluetas y etiquetas de vinilo** (pudiendo incluso duplicar o quitar del panel cualquier vinilo salvo marcar el aviso de que `EL TALLER DE CARLOS` viene preinstalado).
   - **Inspector y Controles Directos de Rotación Completa (`0°–360°` + Espejo):**
     - **Todas las formas del lienzo (siluetas de vinilo, bocetos propios y soportes como barras magnéticas)** deben poder **rotarse libremente** alrededor de su **centro geométrico `(cx, cy)`** para probar cualquier orientación (vertical, horizontal o inclinada).
     - **Doble vía de rotación intuitiva:**
       1. **Tirador circular de rotación (`⟳`) directo sobre el lienzo** encima de la pieza seleccionada para girarla arrastrando con el ratón o el dedo (con *snap* angular suave cada `15°` / `45°` / `90°`, o giro libre de `1°` manteniendo `Shift` o desactivando el imán).
       2. **Barra flotante rápida + Inspector lateral:** botones de 1 clic **`↺ -90°`**, **`↻ +90°`**, **`180°`**, **`-15°` / `+15°`**, deslizador/campo numérico **`Ángulo (0°–360°)`**, botón **`0° (Reset)`**, **`⇄ Voltear / Espejo`** (para invertir hacia qué lado mira un mango o cabezal) y atajo de teclado **`R`** (`+90°`) / **`Shift+R`** (`-90°`).
     - **Geometría exacta tras rotar (crítico):** Al girar una pieza de `W × H` un ángulo `θ`, su caja envolvente real pasa a ser `rot_W = |W·cos(θ)| + |H·sin(θ)|` y `rot_H = |W·sin(θ)| + |H·cos(θ)|` alrededor de `(cx, cy)`. **Tanto las coordenadas `X / Y` respecto a los cantos del panel, como el *snap*, las alertas de invasión de bordes/juntas/tapatornillos y la «Hoja de Cotas de Mi Diseño» deben calcularse siempre con la geometría ya rotada** (indicando además el ángulo `θ°` en la hoja de cotas si `θ != 0°`).
     - Mostrar también `Panel actual (Panel 1..4)`, botón **Separar etiquetas** (en `04` y `12`), **Quitar al cajón (`Supr`)**, flechas de teclado (`±5 mm`, `Shift` `±1 mm`) y **Deshacer / Rehacer (`Ctrl/Cmd+Z`)**.
4. **Alertas Técnicas en Tiempo Real (No bloqueantes):**
   - Detectar en vivo y resaltar con halo ámbar/rojo + mensaje claro si una pieza:
     - Pisa uno de los **16 tapatornillos de esquina** (excepto la rejilla Yeabett arriba en `y = 14 mm`, mostrando ahí una nota verde/informativa recordando la *Opción A: los 2 colisos exteriores a 35,5 cm aprovechan los tirafondos de pared*).
     - Cruza una **junta de `10 mm`** entre tableros o sobresale fuera de los `39,7 × 80 cm`.
5. **Catálogo Lateral Clasificado + Bocetos de Herramientas Propias de Carlos:**
   - Clasificar claramente las piezas con insignias:
     - `EN TU KIT (SOBRE INICIAL)` (`include_in_initial_cut: true`, no preinstaladas).
     - `BAJO DEMANDA (VALE GRATIS)` (`include_in_initial_cut: false`, como sierra, pistola de silicona, cúters, estuche Allen, y futuras piezas) + insignia destacada `¡NUEVA!` si el ítem tiene `"is_new": true` en `config.json`.
     - `SOPORTES Y FERRETERÍA` (accesorios metálicos e imanes zalati).
   - **Creador de «Herramienta Propia (Boceto a medida)»:** Formulario rápido en el panel lateral (`Nombre`, `Ancho en cm`, `Alto en cm`, `Forma: Rectángulo / Silueta vertical / Horizontal`) para que Carlos añada al instante cajas a escala 1:1 de herramientas suyas que aún no estén en el catálogo (p. ej. *«Sargento 45 cm»*, *«Nivel láser»*, *«Llave dinamométrica»*), pruebe dónde caben y te las pida.
6. **Persistencia, Enlace Compartible por WhatsApp y Hoja de Cotas de Montaje:**
   - **Autoguardado automático en `localStorage`** + botones *«Cargar Ejemplo del Manual»* y *«Limpiar Paneles (Empezar de cero)»*.
   - **«Compartir Diseño por Enlace»:** Serializa de forma compacta en el hash de la URL (`#design=...` en Base64 URL-safe) las posiciones, rotaciones, piezas del Vale utilizadas y bocetos a medida creados por Carlos, copiando la URL al portapapeles. Al abrir ese enlace en cualquier navegador se reconstruye exactamente su diseño (ideal para que Carlos te mande su diseño final por WhatsApp y veas qué vinilos nuevos cortarle).
   - **«Ver Mis Cotas de Montaje / Exportar PNG»:** Genera una **Hoja de Montaje personalizada** (imprimible o consultable en el móvil) listando panel por panel las medidas exactas en `cm` desde el canto izquierdo y superior de cada soporte y vinilo colocado, además de descargar una captura **PNG de alta resolución** de su diseño.
7. **Integración del Dominio Oficial `taller.kidux.org` en la Web y en el Manual PDF (`LaTeX`):**
   - Generar `output/web/CNAME` con `taller.kidux.org` (leído de `config["project"]["web_domain"]`) para que GitHub Pages configure automáticamente el dominio personalizado, y usar `https://taller.kidux.org/#design=...` (cuando se abra desde `file://` o mostrar el enlace activo) al compartir diseño.
   - **Actualización obligatoria de `src/manual_builder.py` (`EL_TALLER_DE_CARLOS_Manual.pdf`):**
     - Cargar `\usepackage{qrcode}` (ya verificado en TeX Live 2026) y leer `web_domain` (`taller.kidux.org`) y `web_url` (`https://taller.kidux.org`) desde `config.json`.
     - Integrar la referencia al **Planificador Web Interactivo 1:1 (`taller.kidux.org`)** cuidando las alturas para **mantener exactamente las 9 páginas A4 limpias sin crear páginas huérfanas**:
       1. **Página 1 (Portada):** Mencionar en la bienvenida / ficha rápida el planificador online **`taller.kidux.org`**.
       2. **Página 3 (Plano General Orientativo):** Incluir dentro/junto al recuadro de configuración libre un **código QR vectorial compacto (`\qrcode[height=16mm]{https://taller.kidux.org}`)** + llamada clara a **`taller.kidux.org`** para que Carlos pruebe en el móvil o PC a mover y **rotar** todos los soportes y siluetas antes de taladrar.
       3. **Página 4 (Paso 1 — Paso 0):** Mencionar que puede diseñar primero su distribución en **`taller.kidux.org`** y sacar de ahí la tabla con sus cotas en `cm` para marcar los tableros.
       4. **Página 9 (Tarjetón «VALE POR SILUETAS A MEDIDA»):** Integrar de forma elegante en la placa del Vale un **QR compacto + `taller.kidux.org`**, indicando que ahí irán apareciendo también todas las nuevas siluetas que se diseñen para él y que desde la web puede compartir su diseño por WhatsApp.
   - Documentar en `output/web/README_DEPLOY.md` tanto el despliegue en servidor propio para `taller.kidux.org` como en GitHub Pages con registro DNS `CNAME` apuntando a `<usuario>.github.io`.

---

## 9. Actualización de Medidas Físicas Reales (v1.3) e Impresión Separada Imprenta / Brother

Esta sección prevalece sobre cualquier cota previa de versiones anteriores:

### 9.1 Caja Plástica MoKo (`12,5 × 12,0 cm` escalonada) — Fijación y Kit de 3 Vinilos (`05_fondo_caja_moko.svg`)
- **Geometría física real medida:** Ancho `125,0 mm` × Alto total `120,0 mm`, dividida en:
  - **Bolsillo frontal inferior (la caja en sí):** `125,0 × 75,0 mm` (`y_rel = 45..120 mm` de la caja).
  - **Respaldo trasero superior plano:** `125,0 × 45,0 mm` (`y_rel = 0..45 mm` de la caja, sobresaliendo por encima del bolsillo).
- **Fijación oficial en Manual, Etiquetas y Web:** El imán trasero laminar de la caja MoKo no agarra con suficiente fuerza sobre imanes puntuales ni sobre una sola barra estrecha. **Indicar siempre fijarla directamente a la melamina con la cinta de doble cara extrafuerte (`Bolsa E`)** (con refuerzo opcional de adhesivo polímero). Los **12 imanes redondos `zalati` (`Bolsa D`)** quedan libres al 100% para topes anti-balanceo (sierra, pistola) y puntos magnéticos en los paneles.
- **Replanteamiento de `05_fondo_caja_moko.svg` (`135,0 × 170,0 mm` ensamblado, dividido en 3 sub-vinilos independientes para las 3 superficies planas):**
  1. **Parte 1 — Coronación sobre la madera (`y_local = 0..54,5 mm`, ancho `135,0 mm`, Amarillo Maíz):** Se pega en la melamina **encima del canto superior de `12,0 cm` de la caja** (`50,0 mm` visibles asomando arriba con las siluetas de lápiz de carpintero, rotulador, regla graduada y escuadra + `4,5 mm` de solape oculto tras el borde superior con muescas laterales de enrase en `y = 50,0 mm`).
  2. **Parte 2 — Banda del respaldo superior (`y_local = 61,5..88,5 mm`, `113,0 × 27,0 mm`, centrada en `x = 11..124 mm`, Amarillo Maíz):** Se pega sobre el **plástico trasero superior de `12,5 × 4,5 cm`**. Diseño de **escala/regla técnica milimetrada horizontal** con marcas gruesas (`>= 2,4 mm`) y muesca central de los 2 compartimentos (así no hay saltos de perspectiva con los lápices de arriba).
  3. **Parte 3 — Placa del frontal inferior (`y_local = 105,0..160,0 mm`, `113,0 × 55,0 mm`, centrada en `x = 11..124 mm`, Amarillo Maíz + Blanco Mate):** Se pega en el **frontal visible de plástico de `12,5 × 7,5 cm`** (siempre visible aunque la caja esté llena de lápices): marco técnico esquinado e iconos de compartimentos en **Amarillo Maíz** + palabra **`MARCADO`** (`>= 14,5 mm` alto) en **Blanco Mate**.
  - **En `corte_amarillo_maiz.svg` y `corte_blanco.svg`:** Como las 3 partes amarillas están separadas verticalmente (`7,0 mm` y `16,5 mm`), asegurarse en `layout_and_nesting.py` de empaquetar las **3 piezas amarillas de MoKo por separado** (con canales de tijera `>= 10 mm`) para optimizar vinilo y recortar cada pegatina limpia.
  - **En vistas previas (`plano_general_4_paneles`), figuras del manual (`fig_01`, `fig_03`) y Web (`taller.kidux.org`):** Dibujar la caja MoKo con su escalón real (`45 mm` respaldo + `75 mm` bolsillo) y **mostrar visibles encima del plástico** las Partes 2 y 3 del vinilo (ocultando únicamente los `4,5 mm` del solape de la Parte 1 tras el borde superior). Permitir además separar las 3 partes con `✂ Separar` en la web.

### 9.2 Rejilla de Taladros Yeabett (`39,0 cm` · Agujeros exteriores entre `35 y 36 cm`)
- Reflejar en `fig_02_cotas_taladrado.pdf` y en el **Paso 1** del manual que los 2 colisos exteriores están separados **entre `35 y 36 cm` (`350–360 mm`)**, quedando a **`~1,85–2,35 cm`** de los cantos laterales del tablero de `39,7 cm` (más abiertos que los `3,0 cm` de las esquinas de los otros tableros). Remarcar que es **imprescindible presentar la rejilla real centrada (`3,5 mm` por lado) y marcar con lápiz a través de sus colisos reales** antes de taladrar.

### 9.3 Barras Magnéticas Reales (`31,0 × 2,2 cm` · Pista Magnética Útil = `24,5 cm`)
- Cada barra mide **`310,0 × 22,0 mm`**, pero el imán activo ocupa **solo los `245,0 mm` centrales**; los **`32,5 mm` de cada extremo** son orejetas no magnéticas con los agujeros de los tornillos (`x_rel = 15 mm` y `295 mm`).
- **Ajuste de vinilos:** `12_etiquetas_brocas.svg` pasa a `242,0 × 28,0 mm` (`<= 245 mm`); `14_juego_llaves_fijas.svg` pasa a `172,0 × 222,0 mm` y `15_juego_llaves_allen.svg` a `62,0 × 178,0 mm` (`172 + 10 + 62 = 244 mm <= 245 mm`), quedando 100% dentro del imán activo.
- **Representación visual (Previews, `fig_01`, `fig_03` y Web `taller.kidux.org`):** Dibujar siempre las barras a `310 × 22 mm` diferenciando claramente la **pista magnética central de `24,5 cm`** de las **2 orejetas laterales de `3,25 cm` con sus tornillos**, e incluir una nota en el Paso 2/Paso 4 del manual avisando de colocar las herramientas metálicas dentro de esos `24,5 cm` centrales.

### 9.4 Cinta Transportadora (*Transfer Tape*) en el Kit y en el Manual (Paso 4)
- Actualizar el inventario del `SOBRE VINILOS` y la **Sección 4.2 del Manual** explicando:
  1. Que **algunas piezas compuestas o con letras sueltas ya pueden venir preparadas con cinta transportadora transparente (*Transfer Tape*) encima**, listas para despegar el papel blanco trasero y pegar directamente.
  2. Que además se incluyen **tiras de *Transfer Tape* reutilizables** en el sobre, explicando paso a paso cómo usarlas para transferir de una sola pieza cualquier etiqueta recortada (y recordando que cada tira sirve para varios pegados).

### 9.5 Separación de PDFs: Imprenta (Manual 100g + Vale) vs. Casa en Brother MFC-L2710DW (Hojas A4 `4 × 105×148 mm`)
`src/manual_builder.py` debe generar **3 PDFs independientes** en `output/manual/` (y renderizar sus páginas a PNG para QA):
1. **`EL_TALLER_DE_CARLOS_Manual.pdf` (`8` páginas A4 — Para Imprenta en color):**
   - **Páginas 1–7:** Manual de montaje e instalación completo (para papel A4 de `100 g`).
   - **Página 8:** Tarjetón recortable **«VALE POR SILUETAS DE VINILO A MEDIDA»** con QR a `taller.kidux.org` (**eliminar del manual de Carlos la página de pegatinas de bolsas**, que ahora va en su propio PDF de impresión casera).
2. **`VALE_SILUETAS_CARLOS_A4.pdf` (`1` página A4 — Para Imprenta en cartulina `200–250 g`):**
   - Copia suelta de la página del Tarjetón del Vale para facilitar en la imprenta pedirlo en cartulina gruesa aparte del cuadernillo de `100 g`.
3. **`PEGATINAS_BOLSAS_A4_4x105x148_Brother.pdf` (`1` página A4 — Para imprimir EN CASA en Brother MFC-L2710DW):**
   - Maquetación milimétrica exacta (`\usepackage[a4paper,margin=0mm]{geometry}` + `tikz` en coordenadas absolutas sobre `210,0 × 297,0 mm`) para **hojas adhesivas A4 precortadas en 4 pegatinas de `105,0 × 148,5 mm`** (cortes del papel en `x = 105,0 mm` e `y = 148,5 mm`):
     - **Márgenes seguros Brother MFC-L2710DW (sin impresión a sangre):** Ningún trazo ni texto a menos de **`8,0 mm` de los 4 bordes exteriores del A4** (superando los `4,2 mm` no imprimibles de Brother + holgura de bandeja) ni a menos de **`4,5 mm` de las líneas centrales `x = 105,0` e `y = 148,5 mm`**.
     - **Diseño 100% Blanco y Negro de alto contraste para láser monocromo:** Cabeceras en negro puro `#000000` con texto blanco, bordes negros nítidos y cajas de alerta con trama/borde grueso negro (sin depender de color rojo o gris oscuro).
     - **Distribución en 1 sola hoja A4 con marcas de corte (`✂` a `74,25 mm`):**
       - **Cuadrante Sup-Izq (`0..105 × 0..148,5 mm`):** Partido horizontalmente a `74,25 mm` con línea discontinua y marcas `✂` laterales → arriba **`BOLSA A`** (`105 × 74,25 mm`), abajo **`BOLSA B`** (`105 × 74,25 mm`).
       - **Cuadrante Sup-Der (`105..210 × 0..148,5 mm`):** Partido a `74,25 mm` con marcas `✂` → arriba **`BOLSA C`** (`105 × 74,25 mm`), abajo **`BOLSA E`** (`105 × 74,25 mm`, destacando la cinta doble cara para la caja MoKo).
       - **Cuadrante Inf-Izq (`0..105 × 148,5..297 mm`):** Partido a `74,25 mm` (`y = 222,75 mm`) con marcas `✂` → arriba **`BOLSA D`** (`105 × 74,25 mm`, con alerta destacada **`¡STOP! MÁX. 16 MM · NO TORNILLOS AMAZON`**), abajo **Pegatina Sello de Regalo `EL TALLER DE CARLOS · KIT MODULAR`** (`105 × 74,25 mm` con mini-QR a `taller.kidux.org`).
       - **Cuadrante Inf-Der (`105..210 × 148,5..297 mm`):** Pegatina grande completa (`105 × 148,5 mm` sin partir) para el **`SOBRE VINILOS + TRANSFER TAPE`**.
   - Renderizar también `output/manual/pegatinas_brother_page_01.png` con `gs` y validar en `verify_outputs.py` la existencia y número exacto de páginas de los 3 PDFs (`8`, `1` y `1`).

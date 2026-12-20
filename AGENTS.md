# Flujo de Trabajo Multi-Agente — Proyecto «EL TALLER DE CARLOS»

Este repositorio utiliza una arquitectura disciplinada de **dos agentes especializados** para maximizar la precisión de diseño industrial y minimizar el coste computacional de implementación.

---

## 1. Roles y Responsabilidades

### Agente 1: Arquitecto, Diseñador Industrial y Verificador *(Modelo Avanzado)*
- **Diseño Industrial y Parametrización (`config.json`):** Define todas las cotas reales en milímetros (escala `1:1`), márgenes de seguridad técnicos (esquinas de pared, soporte de 39 cm en tablero de 39,7 cm, espesor de 16 mm), una **distribución orientativa de ejemplo** en los 4 paneles (`1618 × 800 mm`) para ilustrar la vista previa y el plano general, y restricciones físicas de corte en **Cricut Maker 3** (`Smart Vinyl 33 cm × 1,52 m`, ancho máximo útil `297 mm`, ancho seguro de anidado `290 mm`).
- **Especificación Técnica Cerrada (`docs/TECHNICAL_SPEC.md`):** Deja documentada la geometría exacta de cada silueta, reglas de pelado (*weeding*), pipeline de conversión de texto a curvas sin dependencias externas, estructura del manual en **LaTeX (`xelatex`)** y pruebas automáticas.
- **Auditoría y Verificación de Calidad:** Revisa las salidas generadas por el Agente Ejecutor tras cada fase (inspección visual de PNG/PDF renderizados, validación geométrica de SVG para Cricut Design Space, comprobación de ausencia de solapes, textos sin convertir o errores tipográficos/de maquetación en LaTeX) y emite correcciones puntuales si detecta desviaciones.
- **Restricción de coste:** No escribe código repetitivo ni maqueta miles de líneas de SVG/LaTeX directamente salvo ajustes quirúrgicos de diseño o `config.json`.

### Agente 2: Ejecutor Técnico *(Modelo Ligero de Ejecución)*
- **Implementación Fiel:** Lee obligatoriamente `AGENTS.md`, `config.json` y `docs/TECHNICAL_SPEC.md` antes de escribir una sola línea de código.
- **Cero Improvisación Geométrica:** Consume todas las medidas desde `config.json` (nunca *hardcodea* dimensiones parametrizadas como la caja MoKo o los taladros del soporte Yeabett, de modo que cambiar `config.json` y reejecutar regenera todos los entregables automáticamente).
- **Autoverificación Obligatoria:** Antes de dar por terminada una fase, ejecuta el validador `src/verify_outputs.py` y corrige cualquier fallo (colisiones de *bounding boxes*, `<text>` residual en `svg_cricut/`, ancho `> 290 mm`, o *warnings* críticos de `xelatex`) hasta obtener `0 errores`.

---

## 2. Convenciones Globales del Proyecto

1. **Idioma del código vs. contenido final:**
   - **Código fuente (`src/*.py`):** Nombres de variables, funciones, clases, módulos y *docstrings* estándar en **inglés**.
   - **Contenido de usuario (`output/`, `manual/*.tex`, textos de vinilo, vista previa HTML y comunicación):** Íntegramente en **español**.
2. **Unidades y sistema de coordenadas:**
   - Todas las dimensiones internas y atributos SVG están expresados en **milímetros reales (`1 unidad viewBox = 1.0 mm`)** con `width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}"`.
   - Origen `(0, 0)` en la **esquina superior izquierda** de cada panel o lámina de corte.
3. **Entorno local verificado (sin paquetes externos de red):**
   - Intérprete Python: `/opt/homebrew/bin/python3` (Python 3.14, librería estándar únicamente).
   - Conversión vectorial `<text>` → `<path>` y exportación SVG → PDF/PNG: `/opt/homebrew/bin/rsvg-convert`.
   - Tipografías industriales del sistema:
     - Principal vinilos y titulares: `DIN Condensed` (`/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf`).
     - Secundaria / cuerpo técnico manual: `Helvetica Neue` y `Avenir Next Condensed`.
   - Compilador del manual: `/opt/homebrew/bin/xelatex` (TeX Live 2026).

---

## 3. Árbol de Directorios del Proyecto

```text
Amigo Invisible Carlos/
├── AGENTS.md                        # Este documento: protocolo de trabajo entre agentes
├── config.json                      # Fuente única de verdad con todas las cotas parametrizadas (mm)
├── docs/
│   ├── TECHNICAL_SPEC.md            # Especificación cerrada de diseño SVG, Cricut y manual LaTeX
│   └── PROMPTS_EJECUTOR.md          # Prompts listos para lanzar al Agente Ejecutor por fases
├── src/
│   ├── build_all.py                 # Punto de entrada CLI (--phase 1 | --phase 2 | --phase 3 | --all)
│   ├── svg_primitives.py            # Utilidades XML/SVG, paths compuestos y conversión rsvg-convert
│   ├── tool_silhouettes.py          # Generadores vectoriales paramétricos de las piezas de vinilo
│   ├── layout_and_nesting.py        # Plano general 1:1 (4 paneles) y hojas de corte Cricut (<=290 mm)
│   ├── preview_generator.py         # Generador de vista previa HTML interactiva + PNGs de revisión
│   ├── manual_diagrams.py           # Generador de planos técnicos acotados SVG->PDF para LaTeX
│   ├── manual_builder.py            # Generador/compilador del proyecto LaTeX (xelatex)
│   ├── web_planner_generator.py     # Generador de la Web Interactiva 1:1 estática (GitHub Pages / servidor)
│   └── verify_outputs.py            # Suite automática de validación geométrica, Cricut, PDF y Web
├── manual/
│   ├── el_taller_de_carlos_manual.tex  # Código fuente LaTeX A4 generado/mantenido desde config.json
│   └── figures/                     # Diagramas vectoriales PDF embebidos en el manual
└── output/
    ├── svg_editable/                # SVGs 1:1 con capas nombradas y <text> editable (ArtCraft/Illustrator)
    ├── svg_cricut/                  # SVGs 1:1 solo <path> unificados + hojas corte_rojo/blanco/amarillo_maiz.svg
    ├── preview/                     # preview_taller_carlos.html + capturas PNG para revisión visual
    ├── manual/                      # EL_TALLER_DE_CARLOS_Manual.pdf + páginas renderizadas PNG para QA
    └── web/                         # Web app estática desplegable en GitHub Pages / servidor propio
```

---

## 4. Pipeline de Ejecución y Puntos de Control (Fases)

### Fase 1 — Motor Vectorial + Vista Previa Visual 1:1 *(Revisión antes de versión final)*
1. **Ejecutor:** Implementa `svg_primitives.py`, `tool_silhouettes.py`, `layout_and_nesting.py`, `preview_generator.py`, `verify_outputs.py` y `build_all.py --phase 1`.
2. **Salidas de Fase 1:**
   - Todos los recortes individuales en `output/svg_editable/` y `output/svg_cricut/`.
   - Hojas de anidado por color en `output/svg_cricut/` (`corte_rojo.svg`, `corte_blanco.svg`, `corte_amarillo_maiz.svg`).
   - Vista previa completa en `output/preview/preview_taller_carlos.html` y PNGs rasterizados (`plano_general_4_paneles.png`, `catalogo_siluetas.png`, `nesting_cricut.png`).
3. **Verificación (Arquitecto + Usuario):**
   - El Arquitecto inspecciona los PNGs generados y el informe de `verify_outputs.py --phase 1`.
   - El Usuario revisa la estética de las siluetas y el reparto en los 4 paneles (y ajusta en `config.json`, si ya las ha medido, las cotas exactas de la caja MoKo o del soporte de taladros Yeabett).

### Fase 2 — Manual de Montaje e Instalación en LaTeX (PDF A4) + Anexos Recortables
1. **Ejecutor:** Implementa `manual_diagrams.py` y `manual_builder.py`, genera `manual/el_taller_de_carlos_manual.tex`, compila dos pasadas con `xelatex` hacia `output/manual/EL_TALLER_DE_CARLOS_Manual.pdf`, exporta miniaturas PNG de cada página para revisión visual y ejecuta `verify_outputs.py --phase 2`.
2. **Verificación Final (Arquitecto):**
   - Audita página por página las imágenes renderizadas del PDF (portada, checklist de Bolsas A–E, herramientas necesarias, plano general 1:1 presentado explícitamente como **ejemplo orientativo** dejando libertad total a Carlos para ubicar soportes y herramientas, Paso 1 taladrado con cotas técnicas independientes del panel elegido, Paso 2 montaje modular en mesa con alerta roja de tirafondos de 15–16 mm y 2 opciones de caja MoKo, Paso 3 colgado con separadores traseros y crucetas de 10 mm, Paso 4 colocación libre de vinilos/ganchos, etiquetas recortables de bolsas y tarjetón *«Vale por siluetas a medida»*).
   - Valida que al modificar un parámetro en `config.json` y lanzar `python3 src/build_all.py --all`, tanto los SVG como el PDF se regeneran limpiamente en un solo comando.

### Fase 3 — Planificador Web Interactivo 1:1 (GitHub Pages / Servidor Propio)
1. **Ejecutor:** Implementa `src/web_planner_generator.py`, integra `--phase 3` y `--all` en `src/build_all.py` y `src/verify_outputs.py`, y genera en `output/web/` una aplicación web estática sin dependencias de servidor (`index.html`, `styles.css`, `app.js`, `data/catalog_bundle.js`, `data/catalog.json`, `.nojekyll` y `README_DEPLOY.md`).
2. **Sincronización automática con nuevas siluetas:** El catálogo de la web se construye dinámicamente leyendo `config.json` y los SVGs generados por `tool_silhouettes.py`, de modo que cada vez que se diseñe una nueva silueta a medida para Carlos y se ejecute `build_all.py --all`, la pieza aparece automáticamente en la web lista para arrastrar, rotar y probar a escala 1:1.
3. **Verificación Final (Arquitecto):** Audita el paquete `output/web/` (rutas relativas compatibles con subcarpetas de GitHub Pages y apertura local, sintaxis JS limpia, arrastre táctil/ratón de siluetas y accesorios, alertas de colisión con tapatornillos/juntas, enlace compartible por URL hash y exportación de cotas de montaje).

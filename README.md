# EL TALLER DE CARLOS — Sistema Organizador Modular 1:1

Proyecto integral de diseño industrial, corte vectorial en **Cricut Maker 3**, manual técnico en **LaTeX (`xelatex`)** y planificador web interactivo a escala real `1:1` (**[https://taller.kidux.org](https://taller.kidux.org)**).

---

## Planificador Web Interactivo (`1:1`)

- **URL pública:** [https://taller.kidux.org](https://taller.kidux.org) *(desplegada automáticamente en GitHub Pages desde `output/web/`)*
- Permite arrastrar y **rotar (`0°–360°`)** los soportes metálicos y todas las siluetas de vinilo sobre los 4 tableros Melamina Gris Gu (`161,8 × 80 cm`), separar etiquetas individuales, añadir bocetos de herramientas propias, obtener la **Hoja de Cotas en `cm`** y compartir diseños por WhatsApp (`#design=...`).

---

## Estructura de Entregables (`output/`)

- **`output/svg_cricut/`**:
  - `corte_rojo.svg`, `corte_blanco.svg`, `corte_amarillo_maiz.svg`: Hojas de anidado Smart Vinyl sin tapete (`<= 290 mm` ancho, *tight bounding box* exacto) para el pack inicial tricolor.
  - `01` a `16`: Piezas individuales `1:1` en curvas puras `<path>` (incluidas las 5 herramientas reservadas bajo demanda para el Vale).
  - `README_CRICUT.md`: Tabla de verificación de medidas exactas en `cm` al importar en Cricut Design Space.
- **`output/svg_editable/`**: Los 16 archivos SVG a escala `1:1` con capas nombradas y texto `<text>` editable (`DIN Condensed`).
- **`output/manual/`**:
  - `EL_TALLER_DE_CARLOS_Manual.pdf`: Manual de Montaje e Instalación (8 páginas A4 para imprenta en papel `100 g`).
  - `VALE_SILUETAS_CARLOS_A4.pdf`: Tarjetón recortable *«Vale por siluetas de vinilo a medida»* (1 página A4 para cartulina `200–250 g`).
  - `PEGATINAS_BOLSAS_A4_4x105x148_Brother.pdf`: Hoja A4 monocromo de alto contraste para pegatinas precortadas `4 × (105 × 148,5 mm)` en láser **Brother MFC-L2710DW**.
- **`output/web/`**: Aplicación web estática lista para GitHub Pages / servidor propio.

---

## Regeneración Completa Paramétrica

Todas las medidas provienen de `config.json`. Para regenerar SVGs, vistas previas, manuales PDF y el catálogo de la web tras editar `config.json` o añadir nuevas siluetas en `src/tool_silhouettes.py`:

```bash
/opt/homebrew/bin/python3 src/build_all.py --all
/opt/homebrew/bin/python3 src/verify_outputs.py --all
```

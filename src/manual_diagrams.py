"""Technical SVG -> vector PDF diagram generator for the LaTeX assembly manual.

Generates 4 dynamically parameterized engineering diagrams in `manual/figures/`:
1. `fig_01_plano_general.pdf`: Full 1:1 orientative 4-panel elevation (tricolor).
2. `fig_02_cotas_taladrado.pdf`: Corner hole coordinates, Yeabett wire-grid rack
   (39 x 4.5 cm, 35.5 cm outer slots + 2 centered, 3.5 mm side margin), and
   anti-chipping melamine sandwich drilling diagram.
3. `fig_03_montaje_mesa_secciones.pdf`: 16 mm thickness cross-sections comparing
   short 15-16 mm vs forbidden long screws, M5/M6 through-bolts, and MoKo box
   mounting Options A/B (reading dynamic MoKo dimensions from `config.json`).
4. `fig_04_colgado_pared_separadores.pdf`: Wall anchor cross-section with
   Fischer DuoPower 8x40 + 6-8 mm rear spacers + 10 mm joint alignment spacers.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from preview_generator import generate_general_plan_preview
from svg_primitives import RSVG_CONVERT_BIN, build_svg_document, fmt


def convert_svg_to_pdf(svg_path: Path, pdf_path: Path) -> None:
    """Convert an SVG file to crisp vector PDF via `/opt/homebrew/bin/rsvg-convert`."""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [RSVG_CONVERT_BIN, "-f", "pdf", "-o", str(pdf_path), str(svg_path)],
        check=True,
        capture_output=True,
    )


def _es_num(val: float, decimals: int = 1) -> str:
    txt = f"{val:.{decimals}f}"
    if decimals > 0:
        txt = txt.rstrip("0").rstrip(".")
    return txt.replace(".", ",")


def _arrow_h(x0: float, x1: float, y: float, label: str, color: str = "#374151", fs: float = 11.0) -> str:
    mx = (x0 + x1) / 2.0
    return "\n".join(
        [
            f'  <line x1="{fmt(x0)}" y1="{fmt(y)}" x2="{fmt(x1)}" y2="{fmt(y)}" stroke="{color}" stroke-width="1.2"/>',
            f'  <line x1="{fmt(x0)}" y1="{fmt(y - 4.5)}" x2="{fmt(x0)}" y2="{fmt(y + 4.5)}" stroke="{color}" stroke-width="1.2"/>',
            f'  <line x1="{fmt(x1)}" y1="{fmt(y - 4.5)}" x2="{fmt(x1)}" y2="{fmt(y + 4.5)}" stroke="{color}" stroke-width="1.2"/>',
            f'  <rect x="{fmt(mx - len(label) * fs * 0.28 - 4)}" y="{fmt(y - fs * 0.72)}" '
            f'width="{fmt(len(label) * fs * 0.56 + 8)}" height="{fmt(fs * 1.15)}" rx="2" fill="#FFFFFF"/>',
            f'  <text x="{fmt(mx)}" y="{fmt(y + fs * 0.30)}" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="{fmt(fs)}" fill="{color}" text-anchor="middle">{xml_escape(label)}</text>',
        ]
    )


def _arrow_v(x: float, y0: float, y1: float, label: str, color: str = "#374151", fs: float = 11.0) -> str:
    my = (y0 + y1) / 2.0
    return "\n".join(
        [
            f'  <line x1="{fmt(x)}" y1="{fmt(y0)}" x2="{fmt(x)}" y2="{fmt(y1)}" stroke="{color}" stroke-width="1.2"/>',
            f'  <line x1="{fmt(x - 4.5)}" y1="{fmt(y0)}" x2="{fmt(x + 4.5)}" y2="{fmt(y0)}" stroke="{color}" stroke-width="1.2"/>',
            f'  <line x1="{fmt(x - 4.5)}" y1="{fmt(y1)}" x2="{fmt(x + 4.5)}" y2="{fmt(y1)}" stroke="{color}" stroke-width="1.2"/>',
            f'  <g transform="translate({fmt(x - 6)}, {fmt(my)}) rotate(-90)">',
            f'    <text x="0" y="0" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="{fmt(fs)}" fill="{color}" text-anchor="middle">{xml_escape(label)}</text>',
            "  </g>",
        ]
    )


def generate_fig_01_general_plan(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    figures_dir: Path,
    preview_dir: Path,
) -> Path:
    """Export the 1:1 tricolor 4-panel orientative elevation as `fig_01_plano_general.pdf`."""
    plan_svg_path = preview_dir / "plano_general_4_paneles.svg"
    if not plan_svg_path.is_file():
        plan_svg_path, _, _ = generate_general_plan_preview(
            cfg, silhouettes_meta, preview_dir
        )
    # Build a print-optimized copy with explicit manual title
    svg_text = plan_svg_path.read_text(encoding="utf-8")
    svg_text = svg_text.replace(
        "PROPUESTA ORIENTATIVA DE DISTRIBUCIÓN — ESCALA 1:1",
        "EJEMPLO ORIENTATIVO DE DISTRIBUCIÓN — ESCALA 1:1",
    )
    tmp_svg = figures_dir / "fig_01_plano_general.svg"
    tmp_svg.write_text(svg_text, encoding="utf-8")
    pdf_path = figures_dir / "fig_01_plano_general.pdf"
    convert_svg_to_pdf(tmp_svg, pdf_path)
    return pdf_path


def generate_fig_02_drilling_plan(cfg: dict[str, Any], figures_dir: Path) -> Path:
    """Generate `fig_02_cotas_taladrado.pdf` (corners, Yeabett grid, anti-chip method)."""
    panels = cfg["panels"]
    wh = panels["wall_holes"]
    yeabett = cfg["parameterized_accessories"]["yeabett_drill_holder"]

    pw = float(panels["width_mm"])
    ph = float(panels["height_mm"])
    inset_x = float(wh["inset_x_mm"])
    inset_y = float(wh["inset_y_mm"])
    drill_d = float(wh["panel_drill_diameter_mm"])

    yw = float(yeabett["width_mm"])
    yh = float(yeabett["height_mm"])
    yd = float(yeabett["depth_mm"])
    y_margin = float(yeabett["side_margin_mm"])
    y_top = float(yeabett["top_clearance_mm"])
    outer_min = float(yeabett.get("outer_holes_spacing_min_mm", 350.0))
    outer_max = float(yeabett.get("outer_holes_spacing_max_mm", 360.0))
    outer_span_txt = f"{_es_num(outer_min / 10, 0)}–{_es_num(outer_max / 10, 0)} cm ({outer_min:.0f}–{outer_max:.0f} mm)"
    holes_rel = yeabett["mounting_holes_rel_mm"]

    W, H = 900.0, 445.0
    gris = str(cfg["palette"]["melamine_gris_gu"]["hex"])
    amarillo = str(cfg["palette"]["vinyl_maize_yellow_matte"]["hex"])
    rojo = str(cfg["palette"]["vinyl_red_matte"]["hex"])

    body: list[str] = [
        f'  <rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>',
        # Card 1: Standard 4-corner drilling (x=8..278)
        '  <rect x="8" y="8" width="270" height="429" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
        '  <rect x="8" y="8" width="270" height="32" rx="6" fill="#2B2E31"/>',
        '  <rect x="8" y="30" width="270" height="10" fill="#2B2E31"/>',
        '  <text x="143" y="29" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="16" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">1. TALADROS DE ESQUINA (4 TABLEROS)</text>',
        # Scaled board (146 x 294 px representing 397 x 800 mm)
        f'  <rect x="78" y="76" width="146" height="294" rx="2" fill="{gris}" stroke="#111827" stroke-width="1.4"/>',
        _arrow_h(78, 224, 58, f"{pw:.0f} mm ({_es_num(pw / 10, 1)} cm)", "#1F2937", 10.5),
        _arrow_v(58, 76, 370, f"{ph:.0f} mm ({_es_num(ph / 10, 0)} cm)", "#1F2937", 10.5),
    ]

    # 4 corner holes on scaled board (inset 30 mm -> 11 px scaled)
    inset_px = 14.0
    for hx in (78 + inset_px, 224 - inset_px):
        for hy in (76 + inset_px, 370 - inset_px):
            body.append(
                f'  <circle cx="{fmt(hx)}" cy="{fmt(hy)}" r="4.5" fill="{amarillo}" stroke="#111827" stroke-width="1.0"/>'
            )
            body.append(
                f'  <line x1="{fmt(hx - 7)}" y1="{fmt(hy)}" x2="{fmt(hx + 7)}" y2="{fmt(hy)}" stroke="#F4F4F0" stroke-width="0.7"/>'
            )
            body.append(
                f'  <line x1="{fmt(hx)}" y1="{fmt(hy - 7)}" x2="{fmt(hx)}" y2="{fmt(hy + 7)}" stroke="#F4F4F0" stroke-width="0.7"/>'
            )

    # Corner zoom callout inside Card 1
    body.extend(
        [
            '  <rect x="96" y="156" width="110" height="96" rx="4" fill="#1F2225" stroke="#F4B41A" stroke-width="1.2"/>',
            '  <text x="151" y="175" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#F4B41A" text-anchor="middle">DETALLE ESQUINA</text>',
            '  <line x1="112" y1="186" x2="188" y2="186" stroke="#9CA3AF" stroke-width="1.4"/>',
            '  <line x1="112" y1="186" x2="112" y2="242" stroke="#9CA3AF" stroke-width="1.4"/>',
            f'  <circle cx="144" cy="218" r="7" fill="{amarillo}" stroke="#FFFFFF" stroke-width="1.1"/>',
            '  <line x1="112" y1="218" x2="136" y2="218" stroke="#F4F4F0" stroke-width="0.9" stroke-dasharray="2 2"/>',
            '  <line x1="144" y1="186" x2="144" y2="210" stroke="#F4F4F0" stroke-width="0.9" stroke-dasharray="2 2"/>',
            f'  <text x="168" y="206" font-family="Helvetica Neue" font-weight="bold" font-size="9" fill="#F4F4F0">{inset_y:.0f} mm</text>',
            f'  <text x="155" y="236" font-family="Helvetica Neue" font-weight="bold" font-size="9" fill="#F4F4F0">{inset_x:.0f} mm</text>',
            f'  <text x="143" y="395" font-family="Helvetica Neue" font-weight="bold" font-size="10.5" fill="#1F2937" text-anchor="middle">Broca madera Ø {_es_num(drill_d, 1)} mm · 16 agujeros</text>',
            f'  <text x="143" y="411" font-family="Helvetica Neue" font-size="9.5" fill="#4B5563" text-anchor="middle">A {_es_num(inset_x / 10, 1)} cm de cada borde (idéntico en los 4)</text>',
            '  <text x="143" y="425" font-family="Helvetica Neue" font-size="9.0" fill="#6B7280" text-anchor="middle">(Salvo arriba si coincide con la rejilla de taladros)</text>',
        ]
    )

    # Card 2: Yeabett wire-grid drill holder (x=290..626)
    c2_x, c2_w = 290.0, 336.0
    body.extend(
        [
            f'  <rect x="{c2_x:.0f}" y="8" width="{c2_w:.0f}" height="429" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
            f'  <rect x="{c2_x:.0f}" y="8" width="{c2_w:.0f}" height="32" rx="6" fill="#2B2E31"/>',
            f'  <rect x="{c2_x:.0f}" y="30" width="{c2_w:.0f}" height="10" fill="#2B2E31"/>',
            f'  <text x="{c2_x + c2_w / 2:.0f}" y="29" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="16" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">2. REJILLA 4 TALADROS ({_es_num(yw / 10, 0)} × {_es_num(yh / 10, 1)} cm)</text>',
        ]
    )

    # Top of chosen panel drawn wide (scale: 397 mm -> 290 px => 0.7305 px/mm)
    sc = 290.0 / pw
    bx0, by0 = c2_x + 23.0, 76.0
    bw_px, bh_px = pw * sc, 118.0
    rx0 = bx0 + y_margin * sc
    rw_px = yw * sc
    ry0 = by0 + y_top * sc
    rh_px = yh * sc

    body.extend(
        [
            f'  <rect x="{fmt(bx0)}" y="{fmt(by0)}" width="{fmt(bw_px)}" height="{fmt(bh_px)}" rx="2" fill="{gris}" stroke="#111827" stroke-width="1.3"/>',
            # Critical 3.5 mm lateral margin highlights in red
            f'  <rect x="{fmt(bx0)}" y="{fmt(ry0)}" width="{fmt(y_margin * sc)}" height="{fmt(rh_px)}" fill="{rojo}"/>',
            f'  <rect x="{fmt(rx0 + rw_px)}" y="{fmt(ry0)}" width="{fmt(y_margin * sc)}" height="{fmt(rh_px)}" fill="{rojo}"/>',
            # Steel rear mounting plate (390 x 26 mm)
            f'  <rect x="{fmt(rx0)}" y="{fmt(ry0)}" width="{fmt(rw_px)}" height="{fmt(26.0 * sc)}" rx="2" fill="#16181A" stroke="#D1D5DB" stroke-width="1.1"/>',
            # Wire-grid horizontal front rail
            f'  <rect x="{fmt(rx0 + 2)}" y="{fmt(ry0 + rh_px - 6)}" width="{fmt(rw_px - 4)}" height="3.5" rx="1.5" fill="#4B5563" stroke="#9CA3AF" stroke-width="0.7"/>',
        ]
    )

    # 5 wire-grid loop pairs
    slot_w_px = 45.0 * sc
    bridge_w_px = 35.0 * sc
    gx0 = rx0 + (rw_px - (5 * bridge_w_px + 4 * slot_w_px)) / 2.0
    for bi in range(5):
        lx = gx0 + bi * (bridge_w_px + slot_w_px)
        body.append(
            f'  <rect x="{fmt(lx)}" y="{fmt(ry0 + 14)}" width="3" height="{fmt(rh_px - 15)}" fill="#6B7280"/>'
        )
        body.append(
            f'  <rect x="{fmt(lx + bridge_w_px - 3)}" y="{fmt(ry0 + 14)}" width="3" height="{fmt(rh_px - 15)}" fill="#6B7280"/>'
        )

    # 4 slotted mounting holes: outer 2 in RED (wall screws), inner 2 in YELLOW (M5/M6)
    hole_xs_px: list[float] = []
    for idx_h, (hx_r, hy_r) in enumerate(holes_rel):
        px = rx0 + float(hx_r) * sc
        py = ry0 + float(hy_r) * sc
        hole_xs_px.append(px)
        is_outer = idx_h in (0, len(holes_rel) - 1)
        hcol = rojo if is_outer else amarillo
        body.append(
            f'  <rect x="{fmt(px - 6)}" y="{fmt(py - 3.2)}" width="12" height="6.4" rx="3.2" fill="{hcol}" stroke="#FFFFFF" stroke-width="0.9"/>'
        )
        body.append(f'  <circle cx="{fmt(px)}" cy="{fmt(py)}" r="1.8" fill="#111827"/>')

    # Dimension lines for Yeabett
    body.extend(
        [
            _arrow_h(bx0, bx0 + bw_px, 56, f"Tablero {pw:.0f} mm · Rejilla {yw:.0f} mm", "#1F2937", 10.0),
            _arrow_h(hole_xs_px[0], hole_xs_px[-1], by0 + bh_px + 18, f"Colisos exteriores: {outer_span_txt}", rojo, 9.6),
            # Red callout badge for 3.5 mm tight side margin
            f'  <rect x="{c2_x + 18:.0f}" y="232" width="{c2_w - 36:.0f}" height="28" rx="4" fill="#FEF2F2" stroke="{rojo}" stroke-width="1.2"/>',
            f'  <text x="{c2_x + c2_w / 2:.0f}" y="250" font-family="Helvetica Neue" font-weight="bold" font-size="9.6" fill="#991B1B" text-anchor="middle">MARGEN: {_es_num(y_margin, 1)} mm/lado · MARCAR CON LA REJILLA REAL</text>',
            # Option A box (Top-edge shared wall screws)
            f'  <rect x="{c2_x + 18:.0f}" y="270" width="{c2_w - 36:.0f}" height="74" rx="5" fill="#FFFBEB" stroke="{amarillo}" stroke-width="1.3"/>',
            f'  <text x="{c2_x + 28:.0f}" y="287" font-family="Helvetica Neue" font-weight="bold" font-size="9.6" fill="#92400E">OPCIÓN A (Enrasada arriba en y = {y_top:.0f} mm):</text>',
            f'  <circle cx="{c2_x + 33:.0f}" cy="302" r="4" fill="{rojo}"/>',
            f'  <text x="{c2_x + 42:.0f}" y="305" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">2 exteriores (35–36 cm · ~2 cm al borde): a pared (Bolsa A)</text>',
            f'  <circle cx="{c2_x + 33:.0f}" cy="319" r="4" fill="{amarillo}"/>',
            f'  <text x="{c2_x + 42:.0f}" y="322" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">2 centrales: tornillos pasantes M5/M6 + arandela (Bolsa C)</text>',
            f'  <text x="{c2_x + 28:.0f}" y="337" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">Más abiertos que los 3 cm estándar: usar rejilla de plantilla.</text>',
            # Option B box (Independent height)
            f'  <rect x="{c2_x + 18:.0f}" y="352" width="{c2_w - 36:.0f}" height="74" rx="5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.1"/>',
            f'  <text x="{c2_x + 28:.0f}" y="369" font-family="Helvetica Neue" font-weight="bold" font-size="9.8" fill="#1F2937">OPCIÓN B (A cualquier otra altura del panel):</text>',
            f'  <text x="{c2_x + 28:.0f}" y="385" font-family="Helvetica Neue" font-size="9.0" fill="#374151">1. Presenta la rejilla como plantilla y marca los 4 colisos.</text>',
            f'  <text x="{c2_x + 28:.0f}" y="400" font-family="Helvetica Neue" font-size="9.0" fill="#374151">2. Haz agujero guía fino Ø 2,5 mm y luego Ø 5,5–6 mm.</text>',
            f'  <text x="{c2_x + 28:.0f}" y="415" font-family="Helvetica Neue" font-size="9.0" fill="#374151">3. Fija los 4 puntos con M5/M6 + arandela + tuerca (Bolsa C).</text>',
        ]
    )

    # Card 3: Anti-chipping melamine sandwich drilling method (x=638..892)
    c3_x, c3_w = 638.0, 254.0
    cx3 = c3_x + c3_w / 2.0
    body.extend(
        [
            f'  <rect x="{c3_x:.0f}" y="8" width="{c3_w:.0f}" height="429" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
            f'  <rect x="{c3_x:.0f}" y="8" width="{c3_w:.0f}" height="32" rx="6" fill="#2B2E31"/>',
            f'  <rect x="{c3_x:.0f}" y="30" width="{c3_w:.0f}" height="10" fill="#2B2E31"/>',
            f'  <text x="{cx3:.0f}" y="29" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="16" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">3. TALADRADO SIN ASTILLAR</text>',
            # Red NO-HAMMER badge
            f'  <rect x="{c3_x + 24:.0f}" y="54" width="{c3_w - 48:.0f}" height="28" rx="4" fill="{rojo}"/>',
            f'  <text x="{cx3:.0f}" y="72" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="16" letter-spacing="1.0" fill="#FFFFFF" text-anchor="middle">¡SIEMPRE SIN PERCUTOR!</text>',
            # Brad-point wood drill bit pointing straight down
            f'  <rect x="{cx3 - 9:.0f}" y="96" width="18" height="72" rx="2" fill="#4B5563" stroke="#111827" stroke-width="1.2"/>',
            f'  <line x1="{cx3 - 9:.0f}" y1="112" x2="{cx3 + 9:.0f}" y2="126" stroke="#D1D5DB" stroke-width="2.2"/>',
            f'  <line x1="{cx3 - 9:.0f}" y1="130" x2="{cx3 + 9:.0f}" y2="144" stroke="#D1D5DB" stroke-width="2.2"/>',
            f'  <line x1="{cx3 - 9:.0f}" y1="148" x2="{cx3 + 9:.0f}" y2="162" stroke="#D1D5DB" stroke-width="2.2"/>',
            # Brad-point center spur tip
            f'  <polygon points="{cx3 - 9:.0f},168 {cx3 + 9:.0f},168 {cx3 + 3:.0f},174 {cx3:.0f},184 {cx3 - 3:.0f},174" fill="#374151" stroke="#111827" stroke-width="1.0"/>',
            f'  <text x="{cx3 + 22:.0f}" y="128" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#1F2937">Broca madera</text>',
            f'  <text x="{cx3 + 22:.0f}" y="141" font-family="Helvetica Neue" font-size="8.8" fill="#4B5563">punta centradora</text>',
            # Top masking tape strip
            f'  <rect x="{c3_x + 42:.0f}" y="192" width="170" height="8" rx="1.5" fill="#FDE68A" stroke="#D97706" stroke-width="1.0"/>',
            # 16 mm Gris Gu melamine board cross-section
            f'  <rect x="{c3_x + 28:.0f}" y="200" width="198" height="44" rx="2" fill="#9CA3AF" stroke="#111827" stroke-width="1.4"/>',
            f'  <rect x="{c3_x + 28:.0f}" y="200" width="198" height="6" fill="{gris}"/>',
            f'  <rect x="{c3_x + 28:.0f}" y="238" width="198" height="6" fill="{gris}"/>',
            f'  <text x="{cx3:.0f}" y="226" font-family="Helvetica Neue" font-weight="bold" font-size="10.5" fill="#111827" text-anchor="middle">MELAMINA GRIS GU (16 mm)</text>',
            # Bottom masking tape strip
            f'  <rect x="{c3_x + 42:.0f}" y="244" width="170" height="8" rx="1.5" fill="#FDE68A" stroke="#D97706" stroke-width="1.0"/>',
            # Scrap wood martyr block pressed tightly underneath
            f'  <rect x="{c3_x + 28:.0f}" y="252" width="198" height="36" rx="2" fill="#D6A97A" stroke="#78350F" stroke-width="1.3"/>',
            f'  <text x="{cx3:.0f}" y="274" font-family="Helvetica Neue" font-weight="bold" font-size="10.0" fill="#451A03" text-anchor="middle">RETAL MADERA MÁRTIR (APRETADO)</text>',
            # Clean summary steps
            f'  <rect x="{c3_x + 16:.0f}" y="308" width="{c3_w - 32:.0f}" height="118" rx="5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.1"/>',
            f'  <text x="{c3_x + 26:.0f}" y="328" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#1F2937">MÉTODO «SÁNDWICH»:</text>',
            f'  <text x="{c3_x + 26:.0f}" y="346" font-family="Helvetica Neue" font-size="8.9" fill="#374151">1. Pega cinta de carrocero en</text>',
            f'  <text x="{c3_x + 36:.0f}" y="358" font-family="Helvetica Neue" font-size="8.9" fill="#374151">ambas caras antes de marcar.</text>',
            f'  <text x="{c3_x + 26:.0f}" y="376" font-family="Helvetica Neue" font-size="8.9" fill="#374151">2. Apoya firme un retal de madera</text>',
            f'  <text x="{c3_x + 36:.0f}" y="388" font-family="Helvetica Neue" font-size="8.9" fill="#374151">debajo al salir la broca.</text>',
            f'  <text x="{c3_x + 26:.0f}" y="406" font-family="Helvetica Neue" font-size="8.9" fill="#374151">3. Taladra despacio y recto sin</text>',
            f'  <text x="{c3_x + 36:.0f}" y="418" font-family="Helvetica Neue" font-size="8.9" fill="#374151">presionar al final del corte.</text>',
        ]
    )

    svg_str = build_svg_document(W, H, body)
    svg_path = figures_dir / "fig_02_cotas_taladrado.svg"
    pdf_path = figures_dir / "fig_02_cotas_taladrado.pdf"
    svg_path.write_text(svg_str, encoding="utf-8")
    convert_svg_to_pdf(svg_path, pdf_path)
    return pdf_path


def generate_fig_03_bench_sections(cfg: dict[str, Any], figures_dir: Path) -> Path:
    """Generate `fig_03_montaje_mesa_secciones.pdf` (16 mm screw safety, M5/M6, MoKo)."""
    moko = cfg["parameterized_accessories"]["moko_magnetic_box"]
    thick = float(cfg["panels"]["thickness_mm"])
    spacer = float(cfg["panels"]["wall_holes"]["back_spacer_thickness_mm"])
    moko_w = float(moko["width_mm"])
    moko_h = float(moko["height_mm"])
    moko_top_h = float(moko["topper_protrusion_above_mm"])

    W, H = 900.0, 345.0
    gris = str(cfg["palette"]["melamine_gris_gu"]["hex"])
    amarillo = str(cfg["palette"]["vinyl_maize_yellow_matte"]["hex"])
    rojo = str(cfg["palette"]["vinyl_red_matte"]["hex"])
    verde = "#15803D"

    body: list[str] = [
        f'  <rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>',
        # ---- SECTION A: 16 mm Short Screw vs Long Screw (x=8..304) ----
        '  <rect x="8" y="8" width="296" height="329" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
        '  <rect x="8" y="8" width="296" height="30" rx="6" fill="#2B2E31"/>',
        '  <rect x="8" y="28" width="296" height="10" fill="#2B2E31"/>',
        '  <text x="156" y="28" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="15" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">(A) TIRAFONDOS EN MELAMINA 16 mm</text>',
        # OK panel (top half)
        '  <rect x="20" y="48" width="272" height="128" rx="5" fill="#F0FDF4" stroke="#86EFAC" stroke-width="1.2"/>',
        f'  <rect x="28" y="55" width="130" height="20" rx="3" fill="{verde}"/>',
        '  <text x="93" y="69" font-family="Helvetica Neue" font-weight="bold" font-size="9.2" fill="#FFFFFF" text-anchor="middle">CORRECTO (BOLSA D)</text>',
        # 16 mm board vertical slice (x=118..166 -> 48 px = 16 mm => 3 px/mm)
        f'  <rect x="118" y="86" width="48" height="78" fill="#9CA3AF" stroke="#111827" stroke-width="1.3"/>',
        f'  <rect x="118" y="86" width="5" height="78" fill="{gris}"/>',
        f'  <rect x="161" y="86" width="5" height="78" fill="{gris}"/>',
        # Black steel magnetic bar on front (x=96..118)
        '  <rect x="96" y="96" width="22" height="58" rx="2" fill="#16181A" stroke="#6B7280" stroke-width="1.0"/>',
        # Short screw 15 mm (x=96..158 -> stays inside 166!)
        '  <polygon points="90,118 96,121 155,121 160,125 155,129 96,129 90,132" fill="#E5E7EB" stroke="#111827" stroke-width="1.0"/>',
        '  <text x="176" y="114" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#166534">Tirafondo 4 × 16 mm</text>',
        '  <text x="176" y="128" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">Se queda dentro</text>',
        '  <text x="176" y="140" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">de los 16 mm sin</text>',
        '  <text x="176" y="152" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">asomar por detrás.</text>',
        '  <text x="176" y="165" font-family="Helvetica Neue" font-weight="bold" font-size="7.8" fill="#4B5563">Barras 31×2,2 (imán 24,5 cm)</text>',
        # FORBIDDEN panel (bottom half)
        '  <rect x="20" y="186" width="272" height="140" rx="5" fill="#FEF2F2" stroke="#FCA5A5" stroke-width="1.3"/>',
        f'  <rect x="28" y="193" width="184" height="20" rx="3" fill="{rojo}"/>',
        '  <text x="120" y="207" font-family="Helvetica Neue" font-weight="bold" font-size="9.0" fill="#FFFFFF" text-anchor="middle">PROHIBIDO (TORNILLOS LARGOS)</text>',
        f'  <rect x="118" y="224" width="48" height="86" fill="#9CA3AF" stroke="#111827" stroke-width="1.3"/>',
        f'  <rect x="118" y="224" width="5" height="86" fill="{gris}"/>',
        f'  <rect x="161" y="224" width="5" height="86" fill="{gris}"/>',
        '  <rect x="96" y="234" width="22" height="62" rx="2" fill="#16181A" stroke="#6B7280" stroke-width="1.0"/>',
        # Long screw bursting through the back!
        f'  <polygon points="90,258 96,261 206,261 214,265 206,269 96,269 90,272" fill="#EF4444" stroke="#7F1D1D" stroke-width="1.1"/>',
        # Chipping explosion starburst at exit
        f'  <polygon points="166,252 178,244 174,258 184,265 174,272 178,286 166,278" fill="{rojo}" fill-opacity="0.35" stroke="{rojo}" stroke-width="1.0"/>',
        f'  <text x="220" y="258" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#991B1B">¡ATRAVIESA!</text>',
        '  <text x="220" y="272" font-family="Helvetica Neue" font-size="8.6" fill="#7F1D1D">Revienta la cara</text>',
        '  <text x="220" y="284" font-family="Helvetica Neue" font-size="8.6" fill="#7F1D1D">trasera y daña</text>',
        '  <text x="220" y="296" font-family="Helvetica Neue" font-size="8.6" fill="#7F1D1D">la pared.</text>',
        _arrow_h(118, 166, 318, f"{thick:.0f} mm", "#111827", 9.0),
        # ---- SECTION B: Through-bolt M5/M6 Drill Rack (x=316..592) ----
        '  <rect x="316" y="8" width="276" height="329" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
        '  <rect x="316" y="8" width="276" height="30" rx="6" fill="#2B2E31"/>',
        '  <rect x="316" y="28" width="276" height="10" fill="#2B2E31"/>',
        '  <text x="454" y="28" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="15" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">(B) TORNILLO PASANTE TALADROS (BOLSA C)</text>',
        # Vertical 16 mm board (x=428..476)
        f'  <rect x="428" y="72" width="48" height="156" fill="#9CA3AF" stroke="#111827" stroke-width="1.3"/>',
        f'  <rect x="428" y="72" width="5" height="156" fill="{gris}"/>',
        f'  <rect x="471" y="72" width="5" height="156" fill="{gris}"/>',
        # Wire-grid steel plate on front (x=414..428) + projecting wire arm going left
        '  <rect x="414" y="96" width="14" height="92" rx="2" fill="#16181A" stroke="#6B7280" stroke-width="1.1"/>',
        '  <rect x="342" y="170" width="74" height="9" rx="3" fill="#374151" stroke="#111827" stroke-width="1.0"/>',
        # Metric M5/M6 bolt passing completely through
        '  <rect x="404" y="132" width="10" height="20" rx="2" fill="#D1D5DB" stroke="#111827" stroke-width="1.1"/>',
        '  <rect x="414" y="137" width="88" height="10" fill="#E5E7EB" stroke="#111827" stroke-width="1.0"/>',
        # Wide-flange washer behind board (x=476..482)
        f'  <rect x="476" y="120" width="6" height="44" rx="1" fill="{amarillo}" stroke="#92400E" stroke-width="1.0"/>',
        # Hex nut behind washer (x=482..496)
        '  <rect x="482" y="130" width="14" height="24" rx="2" fill="#D1D5DB" stroke="#111827" stroke-width="1.1"/>',
        # Dimension showing ~5-6 mm rear protrusion
        _arrow_h(476, 502, 206, "~5–6 mm", "#B45309", 9.0),
        _arrow_h(428, 476, 56, f"{thick:.0f} mm", "#111827", 9.5),
        # Labels
        '  <text x="374" y="114" font-family="Helvetica Neue" font-weight="bold" font-size="9.0" fill="#1F2937" text-anchor="middle">Pletina acero</text>',
        '  <text x="374" y="126" font-family="Helvetica Neue" font-size="8.4" fill="#4B5563" text-anchor="middle">+ rejilla 19 cm</text>',
        '  <text x="536" y="124" font-family="Helvetica Neue" font-weight="bold" font-size="9.0" fill="#92400E" text-anchor="middle">Arandela</text>',
        '  <text x="536" y="135" font-family="Helvetica Neue" font-size="8.4" fill="#92400E" text-anchor="middle">ala ancha</text>',
        '  <text x="536" y="152" font-family="Helvetica Neue" font-weight="bold" font-size="9.0" fill="#1F2937" text-anchor="middle">+ Tuerca M5</text>',
        # Bottom explanation card
        '  <rect x="330" y="242" width="248" height="82" rx="5" fill="#FFFBEB" stroke="#F4B41A" stroke-width="1.2"/>',
        '  <text x="340" y="260" font-family="Helvetica Neue" font-weight="bold" font-size="9.2" fill="#92400E">POR QUÉ USAMOS SEPARADORES TRASEROS:</text>',
        '  <text x="340" y="276" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">La arandela ancha reparte la carga por detrás</text>',
        '  <text x="340" y="289" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">y la tuerca sobresale ~5 mm. Los separadores</text>',
        f'  <text x="340" y="302" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">de {spacer:.0f} mm (Bolsa B) en el Paso 3 dejan esa</text>',
        '  <text x="340" y="315" font-family="Helvetica Neue" font-size="8.8" fill="#1F2937">cámara libre para que no roce la pared.</text>',
        # ---- SECTION C: Stepped MoKo Box (45 + 75 mm) + Double-Sided Tape + 3 Vinyl Zones (x=604..892) ----
        '  <rect x="604" y="8" width="288" height="329" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
        '  <rect x="604" y="8" width="288" height="30" rx="6" fill="#2B2E31"/>',
        '  <rect x="604" y="28" width="288" height="10" fill="#2B2E31"/>',
        f'  <text x="748" y="28" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="15" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">(C) CAJA MoKo ({moko_w:.0f} × {moko_h:.0f} mm)</text>',
        # Official mounting card: Double-sided tape + 3 flat vinyl zones
        '  <rect x="616" y="48" width="264" height="196" rx="5" fill="#FFFFFF" stroke="#F4B41A" stroke-width="1.3"/>',
        f'  <rect x="624" y="55" width="248" height="18" rx="3" fill="{amarillo}"/>',
        '  <text x="748" y="67.5" font-family="Helvetica Neue" font-weight="bold" font-size="8.4" fill="#111827" text-anchor="middle">FIJACIÓN: CINTA DOBLE CARA EXTRAFUERTE (BOLSA E)</text>',
        # Side section: 16 mm board + Zone 1 topper + red double-sided tape + stepped MoKo box (45 mm upper backplate + 75 mm pocket) + Zone 2 & Zone 3 decals
        f'  <rect x="630" y="84" width="20" height="148" fill="{gris}" stroke="#111827" stroke-width="1.1"/>',
        # Zone 1 vinyl topper on board above box
        f'  <rect x="650" y="84" width="4.5" height="44" fill="{amarillo}"/>',
        # Red double-sided tape along full flat back of MoKo box (y=124..226)
        f'  <rect x="651" y="124" width="5" height="102" fill="{rojo}" fill-opacity="0.90"/>',
        # Stepped MoKo box: upper 45 mm flat backplate (y=124..164, thin) + lower 75 mm projecting pocket (y=164..226, deep)
        '  <polygon points="657,124 667,124 667,164 700,164 700,226 657,226" fill="#16181A" stroke="#6B7280" stroke-width="1.1"/>',
        # Zone 2 yellow scale decal on upper 45 mm backplate face (x=667)
        f'  <rect x="667" y="131" width="4" height="26" fill="{amarillo}"/>',
        # Zone 3 yellow/white MARCADO decal on lower 75 mm pocket front face (x=700)
        f'  <rect x="700" y="172" width="4" height="46" fill="{amarillo}"/>',
        '  <text x="679" y="198" font-family="Helvetica Neue" font-weight="bold" font-size="8.2" fill="#F4F4F0" text-anchor="middle">MoKo</text>',
        # Callout labels for the 3 stepped vinyl zones + tape
        '  <text x="716" y="96" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#B45309">1. Coronación (madera)</text>',
        '  <text x="716" y="108" font-family="Helvetica Neue" font-size="8.1" fill="#4B5563">Con Transfer Tape puesta.</text>',
        '  <text x="716" y="128" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#166534">2. Respaldo (4,5 cm)</text>',
        '  <text x="716" y="140" font-family="Helvetica Neue" font-size="8.1" fill="#4B5563">Ya pegado en la caja.</text>',
        '  <text x="716" y="160" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#166534">3. Frontal 1/4+3/4 (7,5 cm)</text>',
        '  <text x="716" y="172" font-family="Helvetica Neue" font-size="8.1" fill="#4B5563">Ya pegado en la caja.</text>',
        f'  <text x="716" y="194" font-family="Helvetica Neue" font-weight="bold" font-size="8.6" fill="{rojo}">Cinta doble cara (Bolsa E)</text>',
        '  <text x="716" y="206" font-family="Helvetica Neue" font-size="8.1" fill="#4B5563">En todo el dorso plano</text>',
        '  <text x="716" y="217" font-family="Helvetica Neue" font-size="8.1" fill="#4B5563">(+ polímero opcional).</text>',
        # Bottom practical assembly sequence for MoKo box (zero historical commentary)
        '  <rect x="616" y="252" width="264" height="74" rx="5" fill="#F0FDF4" stroke="#86EFAC" stroke-width="1.2"/>',
        '  <text x="626" y="270" font-family="Helvetica Neue" font-weight="bold" font-size="9.0" fill="#166534">ORDEN DE MONTAJE EN CAJA MoKo:</text>',
        '  <text x="626" y="286" font-family="Helvetica Neue" font-size="8.4" fill="#1F2937">1. Limpia trasera y tablero con alcohol.</text>',
        '  <text x="626" y="299" font-family="Helvetica Neue" font-size="8.4" fill="#1F2937">2. Fija la caja a la madera (cinta Bolsa E).</text>',
        '  <text x="626" y="312" font-family="Helvetica Neue" font-size="8.4" fill="#1F2937">3. Alinea arriba la coronación pre-preparada.</text>',
    ]

    svg_str = build_svg_document(W, H, body)
    svg_path = figures_dir / "fig_03_montaje_mesa_secciones.svg"
    pdf_path = figures_dir / "fig_03_montaje_mesa_secciones.pdf"
    svg_path.write_text(svg_str, encoding="utf-8")
    convert_svg_to_pdf(svg_path, pdf_path)
    return pdf_path


def generate_fig_04_wall_hanging(cfg: dict[str, Any], figures_dir: Path) -> Path:
    """Generate `fig_04_colgado_pared_separadores.pdf` (wall anchor + 10 mm joints)."""
    panels = cfg["panels"]
    wh = panels["wall_holes"]
    gap = float(panels["gap_between_panels_mm"])
    spacer = float(wh["back_spacer_thickness_mm"])
    thick = float(panels["thickness_mm"])

    W, H = 900.0, 325.0
    gris = str(cfg["palette"]["melamine_gris_gu"]["hex"])
    amarillo = str(cfg["palette"]["vinyl_maize_yellow_matte"]["hex"])
    rojo = str(cfg["palette"]["vinyl_red_matte"]["hex"])

    body: list[str] = [
        f'  <rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>',
        # ---- LEFT: Wall Anchor Cross-Section (x=8..516) ----
        '  <rect x="8" y="8" width="508" height="309" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
        '  <rect x="8" y="8" width="508" height="30" rx="6" fill="#2B2E31"/>',
        '  <rect x="8" y="28" width="508" height="10" fill="#2B2E31"/>',
        f'  <text x="262" y="28" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="15.5" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">1. ANCLAJE A PARED CON TUERCA ESPACIADORA ({spacer:.0f} mm)</text>',
        # Concrete/brick wall block on left (x=28..198)
        '  <rect x="28" y="66" width="170" height="202" fill="#E5E7EB" stroke="#4B5563" stroke-width="1.5"/>',
    ]

    # Wall diagonal hatch lines
    for hx in range(38, 196, 18):
        body.append(
            f'  <line x1="{hx}" y1="66" x2="{max(28, hx - 30)}" y2="{min(268, 66 + (hx - 28))}" stroke="#CBD5E1" stroke-width="1.1"/>'
        )
    for hy in range(86, 268, 22):
        body.append(
            f'  <line x1="198" y1="{hy}" x2="{max(28, 198 - (268 - hy))}" y2="268" stroke="#CBD5E1" stroke-width="1.1"/>'
        )

    body.extend(
        [
            '  <text x="86" y="92" font-family="Helvetica Neue" font-weight="bold" font-size="10.5" fill="#374151" text-anchor="middle">PARED / MURO</text>',
            '  <text x="86" y="106" font-family="Helvetica Neue" font-size="8.8" fill="#6B7280" text-anchor="middle">Broca pared Ø 8 mm</text>',
            # Rear air gap zone (x=198..232 -> 34 px = 7 mm spacer gap)
            '  <rect x="198" y="66" width="34" height="202" fill="#FFFBEB"/>',
            # 16 mm Gris Gu melamine board (x=232..294 -> 62 px = 16 mm)
            f'  <rect x="232" y="66" width="62" height="202" fill="#9CA3AF" stroke="#111827" stroke-width="1.4"/>',
            f'  <rect x="232" y="66" width="6" height="202" fill="{gris}"/>',
            f'  <rect x="288" y="66" width="6" height="202" fill="{gris}"/>',
            f'  <text x="263" y="92" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#111827" text-anchor="middle">PANEL</text>',
            f'  <text x="263" y="105" font-family="Helvetica Neue" font-size="8.8" fill="#111827" text-anchor="middle">{thick:.0f} mm</text>',
            # Fischer DuoPower 8x40 plug (red+grey bi-material inside wall, x=98..198, y=156..178)
            '  <rect x="98" y="157" width="100" height="20" rx="4" fill="#9CA3AF" stroke="#374151" stroke-width="1.1"/>',
            f'  <rect x="122" y="157" width="44" height="20" fill="{rojo}" fill-opacity="0.88"/>',
            '  <text x="114" y="148" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#991B1B" text-anchor="middle">Taco Fischer DuoPower 8×40</text>',
            # Rear spacer nut M8/M10 (x=198..232, y=148..186) in Bolsas B highlight
            f'  <rect x="199" y="149" width="32" height="36" rx="3" fill="{amarillo}" stroke="#92400E" stroke-width="1.3"/>',
            # Long wall screw 5x60/70 passing from front through board + spacer into plug
            '  <polygon points="108,167 118,163 295,163 306,156 306,178 295,171 118,171" fill="#E5E7EB" stroke="#111827" stroke-width="1.1"/>',
            # Anthracite screw cap snapping onto screw head (x=307..320)
            f'  <path d="M 307 151 L 316 151 C 321 151 323 158 323 167 C 323 176 321 183 316 183 L 307 183 Z" fill="{gris}" stroke="#111827" stroke-width="1.2"/>',
            # Rear M5/M6 nut below (illustrative) showing it stays safely clear of the wall!
            '  <rect x="214" y="218" width="18" height="26" rx="2" fill="#D1D5DB" stroke="#4B5563" stroke-width="1.0"/>',
            '  <text x="150" y="234" font-family="Helvetica Neue" font-size="8.2" fill="#15803D" text-anchor="end">Tuerca trasera M5/M6</text>',
            '  <text x="150" y="245" font-family="Helvetica Neue" font-weight="bold" font-size="8.2" fill="#15803D" text-anchor="end">¡NO toca la pared!</text>',
            '  <line x1="154" y1="232" x2="210" y2="232" stroke="#15803D" stroke-width="1.0" stroke-dasharray="3 2"/>',
            # Dimension arrows
            _arrow_h(198, 232, 286, f"{spacer:.0f} mm", "#B45309", 8.0),
            _arrow_h(232, 294, 286, f"{thick:.0f} mm", "#111827", 9.5),
            # Right side legend inside Left card (x=334..506)
            '  <rect x="334" y="68" width="170" height="226" rx="5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.1"/>',
            '  <text x="344" y="88" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#1F2937">ELEMENTOS DEL ANCLAJE:</text>',
            f'  <circle cx="349" cy="108" r="4" fill="{rojo}"/>',
            '  <text x="358" y="111" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#1F2937">Taco 8×40 (Bolsa A)</text>',
            '  <text x="358" y="122" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">Multimaterial para muro.</text>',
            f'  <circle cx="349" cy="142" r="4" fill="{amarillo}"/>',
            f'  <text x="358" y="145" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#92400E">Tuerca {spacer:.0f} mm (Bolsa B)</text>',
            '  <text x="358" y="156" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">16 espaciadores detrás</text>',
            '  <text x="358" y="166" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">de las 16 esquinas.</text>',
            '  <circle cx="349" cy="186" r="4" fill="#9CA3AF"/>',
            '  <text x="358" y="189" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#1F2937">Tirafondo 5×60/70 (Bolsa A)</text>',
            '  <text x="358" y="200" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">Arriba en taladros, puede</text>',
            '  <text x="358" y="210" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">sujetar también la rejilla.</text>',
            f'  <circle cx="349" cy="230" r="4" fill="{gris}"/>',
            '  <text x="358" y="233" font-family="Helvetica Neue" font-weight="bold" font-size="8.8" fill="#1F2937">Tapatornillos (Bolsa A)</text>',
            '  <text x="358" y="244" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">Acabado oculto antracita.</text>',
            '  <text x="344" y="264" font-family="Helvetica Neue" font-weight="bold" font-size="8.3" fill="#B45309">Truco: sujeta el separador</text>',
            '  <text x="344" y="275" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">trasero con un trozo de cinta</text>',
            '  <text x="344" y="286" font-family="Helvetica Neue" font-size="8.2" fill="#6B7280">al acercar el panel a la pared.</text>',
            # ---- RIGHT: 10 mm Joint Alignment with Level & Spacers (x=528..892) ----
            '  <rect x="528" y="8" width="364" height="309" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
            '  <rect x="528" y="8" width="364" height="30" rx="6" fill="#2B2E31"/>',
            '  <rect x="528" y="28" width="364" height="10" fill="#2B2E31"/>',
            f'  <text x="710" y="28" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="15.5" letter-spacing="0.8" fill="#F4F4F0" text-anchor="middle">2. NIVELACIÓN Y JUNTAS EXACTAS ({gap:.0f} mm)</text>',
            # Spirit level resting across top of Panel 1 and Panel 2
            f'  <rect x="604" y="58" width="212" height="22" rx="3" fill="{amarillo}" stroke="#92400E" stroke-width="1.3"/>',
            '  <rect x="692" y="62" width="36" height="14" rx="4" fill="#ECFDF5" stroke="#065F46" stroke-width="1.0"/>',
            '  <ellipse cx="710" cy="69" rx="7" ry="4.5" fill="#34D399"/>',
            '  <line x1="702" y1="62" x2="702" y2="76" stroke="#065F46" stroke-width="0.9"/>',
            '  <line x1="718" y1="62" x2="718" y2="76" stroke="#065F46" stroke-width="0.9"/>',
            '  <text x="646" y="73" font-family="Helvetica Neue" font-weight="bold" font-size="8.5" fill="#111827" text-anchor="middle">NIVEL</text>',
            '  <text x="774" y="73" font-family="Helvetica Neue" font-weight="bold" font-size="8.5" fill="#111827" text-anchor="middle">A RAS</text>',
            # Panel 1 (left) and Panel 2 (right) with 10 mm spacer cross between them
            f'  <rect x="560" y="84" width="136" height="154" rx="2" fill="{gris}" stroke="#111827" stroke-width="1.3"/>',
            f'  <rect x="724" y="84" width="136" height="154" rx="2" fill="{gris}" stroke="#111827" stroke-width="1.3"/>',
            '  <text x="628" y="164" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="20" fill="#F4F4F0" text-anchor="middle">PANEL N</text>',
            '  <text x="792" y="164" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" font-size="20" fill="#F4F4F0" text-anchor="middle">PANEL N+1</text>',
            # Two 10 mm joint spacers (top & bottom in the 28 px visual gap x=696..724)
            f'  <rect x="697" y="108" width="26" height="18" rx="3" fill="{rojo}" stroke="#7F1D1D" stroke-width="1.1"/>',
            '  <text x="710" y="120" font-family="Helvetica Neue" font-weight="bold" font-size="8.0" fill="#FFFFFF" text-anchor="middle">10</text>',
            f'  <rect x="697" y="198" width="26" height="18" rx="3" fill="{rojo}" stroke="#7F1D1D" stroke-width="1.1"/>',
            '  <text x="710" y="210" font-family="Helvetica Neue" font-weight="bold" font-size="8.0" fill="#FFFFFF" text-anchor="middle">10</text>',
            _arrow_h(696, 724, 254, f"{gap:.0f} mm (1 cm)", rojo, 9.5),
            '  <text x="710" y="282" font-family="Helvetica Neue" font-weight="bold" font-size="9.5" fill="#1F2937" text-anchor="middle">Usa los separadores de junta (Bolsa B)</text>',
            '  <text x="710" y="296" font-family="Helvetica Neue" font-size="8.8" fill="#4B5563" text-anchor="middle">Apoya el siguiente tablero contra las cuñas de 10 mm</text>',
            '  <text x="710" y="308" font-family="Helvetica Neue" font-size="8.8" fill="#4B5563" text-anchor="middle">y enrasa el borde superior con el nivel sin medir.</text>',
        ]
    )

    svg_str = build_svg_document(W, H, body)
    svg_path = figures_dir / "fig_04_colgado_pared_separadores.svg"
    pdf_path = figures_dir / "fig_04_colgado_pared_separadores.pdf"
    svg_path.write_text(svg_str, encoding="utf-8")
    convert_svg_to_pdf(svg_path, pdf_path)
    return pdf_path


def generate_all_manual_diagrams(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    figures_dir: Path,
    preview_dir: Path,
) -> dict[str, Path]:
    """Generate all 4 vector PDF diagrams required by the Phase 2 LaTeX manual."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    return {
        "fig_01": generate_fig_01_general_plan(cfg, silhouettes_meta, figures_dir, preview_dir),
        "fig_02": generate_fig_02_drilling_plan(cfg, figures_dir),
        "fig_03": generate_fig_03_bench_sections(cfg, figures_dir),
        "fig_04": generate_fig_04_wall_hanging(cfg, figures_dir),
    }

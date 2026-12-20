"""Visual 1:1 preview SVG, PNG, and self-contained interactive HTML generator.

Produces:
- `output/preview/plano_general_4_paneles.svg` & `.png` (`rsvg-convert -w 2400`)
- `output/preview/catalogo_siluetas.svg` & `.png` (`rsvg-convert -w 2200`)
- `output/preview/nesting_cricut_preview.svg` & `.png` (`rsvg-convert -w 2000`)
- `output/preview/preview_taller_carlos.html`
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from svg_primitives import (
    SVG_NS,
    VINYL_COLOR_KEYS,
    build_svg_document,
    fmt,
    path_d_bbox,
    render_svg_to_png,
    snap_fill_to_vinyl_palette,
    svg_tight_bbox,
    translate_path_d,
)


def _extract_cricut_paths(cricut_svg: str) -> list[tuple[str, str, str]]:
    """Extract `(d, fill_rule, fill_hex)` tuples from a multicolor Cricut SVG."""
    root = ET.fromstring(cricut_svg)
    out: list[tuple[str, str, str]] = []
    for elem in root.iter(f"{{{SVG_NS}}}path"):
        d = elem.attrib.get("d", "").strip()
        if d:
            out.append(
                (
                    d,
                    elem.attrib.get("fill-rule", "evenodd"),
                    elem.attrib.get("fill", "#F4B41A"),
                )
            )
    return out


def _item_color_keys(cfg: dict[str, Any], cricut_svg: str) -> list[str]:
    """Return ordered vinyl color keys present in a Cricut SVG."""
    root = ET.fromstring(cricut_svg)
    found: set[str] = set()
    for elem in root.iter(f"{{{SVG_NS}}}path"):
        ck, _ = snap_fill_to_vinyl_palette(elem.attrib.get("fill"), cfg)
        found.add(ck)
    return [ck for ck in VINYL_COLOR_KEYS if ck in found]


def _dim_arrow_h(x0: float, x1: float, y: float, label: str, font_size: float = 16.0) -> str:
    """Horizontal architectural dimension line with ticks and centered label."""
    mx = (x0 + x1) / 2.0
    tick = 6.0
    return "\n".join(
        [
            f'    <line x1="{fmt(x0)}" y1="{fmt(y)}" x2="{fmt(x1)}" y2="{fmt(y)}" stroke="#4B5563" stroke-width="1.4"/>',
            f'    <line x1="{fmt(x0)}" y1="{fmt(y - tick)}" x2="{fmt(x0)}" y2="{fmt(y + tick)}" stroke="#4B5563" stroke-width="1.4"/>',
            f'    <line x1="{fmt(x1)}" y1="{fmt(y - tick)}" x2="{fmt(x1)}" y2="{fmt(y + tick)}" stroke="#4B5563" stroke-width="1.4"/>',
            f'    <rect x="{fmt(mx - len(label) * font_size * 0.28 - 6)}" y="{fmt(y - font_size * 0.65)}" '
            f'width="{fmt(len(label) * font_size * 0.56 + 12)}" height="{fmt(font_size * 1.15)}" rx="3" fill="#EEF0F3"/>',
            f'    <text x="{fmt(mx)}" y="{fmt(y + font_size * 0.32)}" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="{fmt(font_size)}" fill="#1F2937" text-anchor="middle">{xml_escape(label)}</text>',
        ]
    )


def _dim_arrow_v(x: float, y0: float, y1: float, label: str, font_size: float = 16.0) -> str:
    """Vertical architectural dimension line with ticks and rotated centered label."""
    my = (y0 + y1) / 2.0
    tick = 6.0
    return "\n".join(
        [
            f'    <line x1="{fmt(x)}" y1="{fmt(y0)}" x2="{fmt(x)}" y2="{fmt(y1)}" stroke="#4B5563" stroke-width="1.4"/>',
            f'    <line x1="{fmt(x - tick)}" y1="{fmt(y0)}" x2="{fmt(x + tick)}" y2="{fmt(y0)}" stroke="#4B5563" stroke-width="1.4"/>',
            f'    <line x1="{fmt(x - tick)}" y1="{fmt(y1)}" x2="{fmt(x + tick)}" y2="{fmt(y1)}" stroke="#4B5563" stroke-width="1.4"/>',
            f'    <g transform="translate({fmt(x - 10)}, {fmt(my)}) rotate(-90)">',
            f'      <text x="0" y="0" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="{fmt(font_size)}" fill="#1F2937" text-anchor="middle">{xml_escape(label)}</text>',
            "    </g>",
        ]
    )


def _render_hardware_svg(
    hw: dict[str, Any],
    cfg: dict[str, Any],
    origin_x: float,
    origin_y: float,
) -> str:
    """Render one semi-translucent dark steel physical accessory at exact 1:1 mm."""
    x = origin_x + float(hw["x_mm"])
    y = origin_y + float(hw["y_mm"])
    w = float(hw["width_mm"])
    h = float(hw["height_mm"])
    hw_type = str(hw["type"])
    hw_black = str(cfg["palette"]["hardware_black"]["hex"])
    mag_track = str(cfg["palette"]["magnetic_track"]["hex"])
    acc = cfg["parameterized_accessories"]

    parts: list[str] = [f'    <g id="{xml_escape(hw["id"])}" class="hardware-item">']

    if hw_type == "parfco_screwdriver_holder":
        # Black carbon-steel shelf with 25 top holes & 3 mounting screws
        parts.append(
            f'      <rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'rx="3" fill="{hw_black}" fill-opacity="0.88" stroke="#6B7280" stroke-width="1.3"/>'
        )
        # Top lip with screwdriver hole dots
        parts.append(
            f'      <rect x="{fmt(x + 4)}" y="{fmt(y + 4)}" width="{fmt(w - 8)}" height="11" '
            f'rx="2" fill="#2A2E33" stroke="#525860" stroke-width="0.8"/>'
        )
        holes_n = int(acc["parfco_screwdriver_holder"].get("holes_count", 25))
        step = (w - 24.0) / max(1, holes_n - 1)
        for i in range(holes_n):
            hx = x + 12.0 + i * step
            parts.append(
                f'      <circle cx="{fmt(hx)}" cy="{fmt(y + 9.5)}" r="2.4" fill="#111315" stroke="#6B7280" stroke-width="0.6"/>'
            )
        for rx in acc["parfco_screwdriver_holder"]["mounting_holes_rel_x_mm"]:
            parts.append(
                f'      <circle cx="{fmt(x + float(rx))}" cy="{fmt(y + h - 7.5)}" r="3.2" fill="#9CA3AF" stroke="#111315" stroke-width="1"/>'
            )
        parts.append(
            f'      <text x="{fmt(x + w / 2)}" y="{fmt(y + 26.5)}" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="10.0" fill="#D1D5DB" text-anchor="middle">PORTADESTORNILLADORES</text>'
        )

    elif hw_type == "moko_magnetic_box":
        moko = acc["moko_magnetic_box"]
        upper_h = float(moko.get("upper_backplate_height_mm", 45.0))
        front_h = float(moko.get("front_pocket_height_mm", h - upper_h))
        # Upper flat plastic backplate (125 x 45 mm)
        parts.append(
            f'      <rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(upper_h + 4)}" '
            f'rx="5" fill="#1C1F23" fill-opacity="0.96" stroke="#717882" stroke-width="1.3"/>'
        )
        # Lower stepped projecting front pocket (125 x 75 mm)
        parts.append(
            f'      <rect x="{fmt(x)}" y="{fmt(y + upper_h)}" width="{fmt(w)}" height="{fmt(front_h)}" '
            f'rx="5" fill="{hw_black}" fill-opacity="0.98" stroke="#9CA3AF" stroke-width="1.5"/>'
        )
        # Step rim highlight separating upper 45 mm backplate and 75 mm front pocket
        parts.append(
            f'      <line x1="{fmt(x + 2)}" y1="{fmt(y + upper_h)}" x2="{fmt(x + w - 2)}" y2="{fmt(y + upper_h)}" '
            f'stroke="#9CA3AF" stroke-width="1.6"/>'
        )
        # Real 1/4 left compartment interior divider line inside upper backplate
        left_ratio = float(moko.get("left_compartment_ratio", 0.25))
        parts.append(
            f'      <line x1="{fmt(x + w * left_ratio)}" y1="{fmt(y + 2)}" x2="{fmt(x + w * left_ratio)}" y2="{fmt(y + upper_h - 1)}" '
            f'stroke="#4B5563" stroke-width="1.2" stroke-dasharray="3 2.5"/>'
        )

    elif hw_type == "yeabett_drill_holder":
        yeabett = acc["yeabett_drill_holder"]
        # Real wire-grid rack: 390 x 45 mm flat rear mounting bar + horizontal front wire rail + 5 U-wire fingers (4 slots of 45 mm)
        bar_h = 26.0
        # Flat rear steel mounting strip (top 26 mm of the 45 mm height)
        parts.append(
            f'      <rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(bar_h)}" '
            f'rx="2.5" fill="{hw_black}" fill-opacity="0.92" stroke="#9CA3AF" stroke-width="1.3"/>'
        )
        # 4 slotted mounting holes in a single horizontal row (outer 35.5 cm + 2 centered)
        for hx_rel, hy_rel in yeabett["mounting_holes_rel_mm"]:
            parts.append(
                f'      <rect x="{fmt(x + float(hx_rel) - 6.0)}" y="{fmt(y + float(hy_rel) - 3.2)}" '
                f'width="12.0" height="6.4" rx="3.2" fill="#F4B41A" stroke="#111315" stroke-width="1.0"/>'
            )
            parts.append(
                f'      <circle cx="{fmt(x + float(hx_rel))}" cy="{fmt(y + float(hy_rel))}" r="1.9" fill="#111315"/>'
            )
        # 5 wire-grid finger loops projecting forward (4 slots of 45 mm between 35 mm bridges)
        slot_w = float(yeabett.get("slot_width_mm", 45.0))
        bridge_w = float(yeabett.get("bridge_width_mm", 35.0))
        # Total span of 5 bridges + 4 slots = 5*35 + 4*45 = 355 mm centered inside 390 mm
        grid_x0 = x + (w - (5 * bridge_w + 4 * slot_w)) / 2.0
        for b_idx in range(5):
            bx = grid_x0 + b_idx * (bridge_w + slot_w)
            # Vertical welded wire legs dropping from bar to front rail (y .. y + h)
            parts.append(
                f'      <rect x="{fmt(bx)}" y="{fmt(y + 18)}" width="4.2" height="{fmt(h - 18)}" rx="1.5" fill="#4B5563" stroke="#111315" stroke-width="0.7"/>'
            )
            parts.append(
                f'      <rect x="{fmt(bx + bridge_w - 4.2)}" y="{fmt(y + 18)}" width="4.2" height="{fmt(h - 18)}" rx="1.5" fill="#4B5563" stroke="#111315" stroke-width="0.7"/>'
            )
            # Front wire loop bar representing the 19 cm projecting cradle finger
            parts.append(
                f'      <rect x="{fmt(bx)}" y="{fmt(y + h - 4.5)}" width="{fmt(bridge_w)}" height="4.5" rx="2" fill="#6B7280" stroke="#111315" stroke-width="0.7"/>'
            )
        # Horizontal front crossbar joining all 5 wire loops
        parts.append(
            f'      <rect x="{fmt(x + 2)}" y="{fmt(y + h - 10.0)}" width="{fmt(w - 4)}" height="4.5" rx="2" fill="#374151" stroke="#9CA3AF" stroke-width="0.8"/>'
        )
        # Subtle dashed clearance zone showing where the 4 hanging drills drop below the wire grid
        parts.append(
            f'      <rect x="{fmt(x + 12)}" y="{fmt(y + h + 10)}" width="{fmt(w - 24)}" height="270" '
            f'rx="6" fill="none" stroke="#9CA3AF" stroke-opacity="0.30" stroke-width="1.1" stroke-dasharray="6 5"/>'
        )
        parts.append(
            f'      <text x="{fmt(x + w / 2)}" y="{fmt(y + h + 122)}" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="11.5" fill="#E5E7EB" fill-opacity="0.80" text-anchor="middle">SOPORTE DE 4 TALADROS (39 × 4,5 cm · fondo 19 cm)</text>'
        )
        parts.append(
            f'      <text x="{fmt(x + w / 2)}" y="{fmt(y + h + 141)}" font-family="Helvetica Neue" '
            f'font-size="9.6" fill="#D1D5DB" fill-opacity="0.85" text-anchor="middle">Espacio para taladros y atornilladores colgados</text>'
        )
        parts.append(
            f'      <text x="{fmt(x + w / 2)}" y="{fmt(y + h + 159)}" font-family="Helvetica Neue" '
            f'font-size="9.0" fill="#F4B41A" fill-opacity="0.86" text-anchor="middle">2 exteriores (35–36 cm) a pared · 2 centrales pasantes M5/M6</text>'
        )

    elif hw_type == "magnetic_bar_30cm":
        bar_cfg = acc["magnetic_bar_30cm"]
        active_w = float(bar_cfg.get("active_magnetic_width_mm", 245.0))
        ear_w = float(bar_cfg.get("dead_end_ear_mm", (w - active_w) / 2.0))
        # Full 310 x 22 mm steel body (including 32.5 mm non-magnetic mounting ears)
        parts.append(
            f'      <rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'rx="2.5" fill="{hw_black}" fill-opacity="0.90" stroke="#717882" stroke-width="1.2"/>'
        )
        # Central 245 mm active magnetic track distinctly shaded
        parts.append(
            f'      <rect x="{fmt(x + ear_w)}" y="{fmt(y + 2.2)}" width="{fmt(active_w)}" height="{fmt(h - 4.4)}" '
            f'rx="1.5" fill="{mag_track}" stroke="#F4B41A" stroke-opacity="0.55" stroke-width="0.9"/>'
        )
        for bx_div in (x + ear_w, x + w - ear_w):
            parts.append(
                f'      <line x1="{fmt(bx_div)}" y1="{fmt(y)}" x2="{fmt(bx_div)}" y2="{fmt(y + h)}" '
                f'stroke="#9CA3AF" stroke-width="1.0" stroke-dasharray="2.5 2"/>'
            )
        for rx in bar_cfg["mounting_holes_rel_x_mm"]:
            parts.append(
                f'      <circle cx="{fmt(x + float(rx))}" cy="{fmt(y + h / 2)}" r="3.4" fill="#9CA3AF" stroke="#111315" stroke-width="0.9"/>'
            )
        parts.append(
            f'      <text x="{fmt(x + w / 2)}" y="{fmt(y + h / 2 + 3.0)}" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="8.8" fill="#F4F4F0" text-anchor="middle">BARRA MAGNÉTICA</text>'
        )

    parts.append("    </g>")
    return "\n".join(parts)


def generate_general_plan_preview(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    preview_dir: Path,
) -> tuple[Path, Path, str]:
    """Generate 1:1 `plano_general_4_paneles.svg` and `.png` (`w=2400`)."""
    panels_cfg = cfg["panels"]
    panel_w = float(panels_cfg["width_mm"])
    panel_h = float(panels_cfg["height_mm"])
    gap = float(panels_cfg["gap_between_panels_mm"])
    total_w = float(panels_cfg["total_width_mm"])
    gris_gu = str(cfg["palette"]["melamine_gris_gu"]["hex"])
    wall_holes = panels_cfg["wall_holes"]
    inset_x = float(wall_holes["inset_x_mm"])
    inset_y = float(wall_holes["inset_y_mm"])
    cap_r = float(wall_holes["screw_cap_diameter_mm"]) / 2.0

    # Framing around the 1618 x 800 mm wall assembly (in mm)
    pad_left = 105.0
    pad_right = 85.0
    pad_top = 185.0
    pad_bottom = 95.0
    canvas_w = total_w + pad_left + pad_right
    canvas_h = panel_h + pad_top + pad_bottom
    ox, oy = pad_left, pad_top

    body: list[str] = [
        # Architectural light wall background
        f'  <rect x="0" y="0" width="{fmt(canvas_w)}" height="{fmt(canvas_h)}" fill="#EEF0F3"/>',
        # Top title banner strip
        f'  <rect x="0" y="0" width="{fmt(canvas_w)}" height="92" fill="#2B2E31"/>',
        f'  <rect x="0" y="88" width="{fmt(canvas_w)}" height="4" fill="#F4B41A"/>',
        f'  <text x="{fmt(ox)}" y="44" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" '
        f'font-size="36" letter-spacing="1.6" fill="#F4F4F0">'
        f'PROPUESTA ORIENTATIVA DE DISTRIBUCIÓN — ESCALA 1:1 ({f"{total_w / 10:.1f}".replace(".", ",")} × {f"{panel_h / 10:.1f}".replace(".", ",")} cm)</text>',
        f'  <text x="{fmt(ox)}" y="72" font-family="Helvetica Neue" font-size="15.5" fill="#D1D5DB">'
        f'Solo el rótulo «EL TALLER DE CARLOS» va preinstalado · Tableros vírgenes sin agujeros · '
        f'Configuración 100% libre de soportes, herramientas y vinilos</text>',
        # Outer dimension lines
        '  <g id="layer_dimensions">',
        _dim_arrow_h(ox, ox + total_w, oy - 56.0, f"ANCHO TOTAL: {total_w:.0f} mm ({f'{total_w / 10:.1f}'.replace('.', ',')} cm)", 17.0),
        _dim_arrow_v(ox - 46.0, oy, oy + panel_h, f"ALTO: {panel_h:.0f} mm ({f'{panel_h / 10:.1f}'.replace('.', ',')} cm)", 17.0),
    ]

    # Per-panel top dimensions & gap indicators
    for idx, pdef in enumerate(panels_cfg["definitions"]):
        px = ox + float(pdef["offset_x_mm"])
        body.append(_dim_arrow_h(px, px + panel_w, oy - 24.0, f"{panel_w:.0f} mm", 14.0))
        if idx < len(panels_cfg["definitions"]) - 1:
            gx = px + panel_w + gap / 2.0
            body.append(
                f'    <text x="{fmt(gx)}" y="{fmt(oy - 10)}" font-family="Helvetica Neue" font-weight="bold" '
                f'font-size="11" fill="#D62828" text-anchor="middle">{gap:.0f}</text>'
            )
    body.append("  </g>")

    # 4 Gris Gu melamine panels + corner wall screw caps + zone labels
    body.append('  <g id="layer_panels">')
    panel_offsets: dict[str, float] = {}
    for pdef in panels_cfg["definitions"]:
        pid = str(pdef["id"])
        px = ox + float(pdef["offset_x_mm"])
        panel_offsets[pid] = px
        # Drop shadow
        body.append(
            f'    <rect x="{fmt(px + 4)}" y="{fmt(oy + 5)}" width="{fmt(panel_w)}" height="{fmt(panel_h)}" '
            f'rx="2" fill="#000000" fill-opacity="0.16"/>'
        )
        # Main Gris Gu melamine board
        body.append(
            f'    <rect x="{fmt(px)}" y="{fmt(oy)}" width="{fmt(panel_w)}" height="{fmt(panel_h)}" '
            f'rx="1.5" fill="{gris_gu}" stroke="#1A1C1E" stroke-width="1.6"/>'
        )
        # 4 corner screw caps (Ø 14 mm at 30 mm inset)
        for cx_rel in (inset_x, panel_w - inset_x):
            for cy_rel in (inset_y, panel_h - inset_y):
                body.append(
                    f'    <circle cx="{fmt(px + cx_rel)}" cy="{fmt(oy + cy_rel)}" r="{fmt(cap_r)}" '
                    f'fill="#1B1D1F" stroke="#525860" stroke-width="1.3"/>'
                )
                body.append(
                    f'    <circle cx="{fmt(px + cx_rel)}" cy="{fmt(oy + cy_rel)}" r="2.2" fill="#3B4046"/>'
                )
        # Bottom panel title only (clean product-manual look, no redundant zone subtitles)
        body.append(
            f'    <text x="{fmt(px + panel_w / 2)}" y="{fmt(oy + panel_h + 34)}" '
            f'font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" '
            f'font-size="22" fill="#2B2E31" text-anchor="middle">{xml_escape(pdef["name"].upper())}</text>'
        )

    # Free expansion zone callouts: Panel 2 right, Panel 3 left of drill-bit bar, and entire Panel 4 (incl. 3rd bar)
    p2_x = panel_offsets["panel_2"]
    p3_x = panel_offsets["panel_3"]
    p4_x = panel_offsets["panel_4"]
    body.extend(
        [
            # Free expansion zone in Panel 2
            f'    <path d="M {fmt(p2_x + 22)} {fmt(oy + 144)} '
            f'L {fmt(p2_x + 375)} {fmt(oy + 144)} '
            f'L {fmt(p2_x + 375)} {fmt(oy + 402)} '
            f'L {fmt(p2_x + 276)} {fmt(oy + 402)} '
            f'L {fmt(p2_x + 276)} {fmt(oy + 588)} '
            f'L {fmt(p2_x + 22)} {fmt(oy + 588)} Z" '
            f'fill="none" stroke="#F4B41A" stroke-opacity="0.48" stroke-width="1.5" stroke-dasharray="8 6" stroke-linejoin="round"/>',
            f'    <text x="{fmt(p2_x + 198)}" y="{fmt(oy + 272)}" font-family="DIN Condensed" '
            f'font-weight="bold" font-stretch="condensed" font-size="22" letter-spacing="1.4" '
            f'fill="#F4B41A" fill-opacity="0.84" text-anchor="middle">ZONA LIBRE</text>',
            f'    <text x="{fmt(p2_x + 198)}" y="{fmt(oy + 298)}" font-family="Helvetica Neue" '
            f'font-size="10.2" fill="#D1D5DB" fill-opacity="0.86" text-anchor="middle">'
            f'Espacio para herramientas adicionales y nuevas siluetas</text>',
            f'    <text x="{fmt(p2_x + 198)}" y="{fmt(oy + 317)}" font-family="Helvetica Neue" '
            f'font-size="9.6" fill="#9CA3AF" text-anchor="middle">'
            f'(Llave de fuerza, tenazas, escuadra, sargentos...)</text>',
            # Additional side free space in Panel 3 to the left of the 310 mm drill-bit bar
            f'    <rect x="{fmt(p3_x + 12)}" y="{fmt(oy + 602)}" width="62" height="138" '
            f'rx="6" fill="none" stroke="#F4B41A" stroke-opacity="0.44" stroke-width="1.3" stroke-dasharray="6 5"/>',
            f'    <text x="{fmt(p3_x + 43)}" y="{fmt(oy + 668)}" font-family="DIN Condensed" '
            f'font-weight="bold" font-stretch="condensed" font-size="15.0" letter-spacing="1.0" '
            f'fill="#F4B41A" fill-opacity="0.82" text-anchor="middle">LIBRE</text>',
            f'    <text x="{fmt(p3_x + 43)}" y="{fmt(oy + 686)}" font-family="Helvetica Neue" '
            f'font-size="8.6" fill="#9CA3AF" text-anchor="middle">Accesorios</text>',
            # Large free expansion zone across Panel 4
            f'    <rect x="{fmt(p4_x + 6)}" y="{fmt(oy + 58)}" width="{fmt(panel_w - 12)}" height="692" '
            f'rx="8" fill="none" stroke="#F4B41A" stroke-opacity="0.50" stroke-width="1.6" stroke-dasharray="8 6"/>',
            f'    <text x="{fmt(p4_x + panel_w / 2)}" y="{fmt(oy + 350)}" font-family="DIN Condensed" '
            f'font-weight="bold" font-stretch="condensed" font-size="25" letter-spacing="1.4" '
            f'fill="#F4B41A" fill-opacity="0.85" text-anchor="middle">ZONA DE AMPLIACIÓN LIBRE</text>',
            f'    <text x="{fmt(p4_x + panel_w / 2)}" y="{fmt(oy + 380)}" font-family="Helvetica Neue" '
            f'font-size="11.0" fill="#D1D5DB" fill-opacity="0.88" text-anchor="middle">'
            f'Espacio reservado para nuevas herramientas de taller</text>',
            f'    <text x="{fmt(p4_x + panel_w / 2)}" y="{fmt(oy + 401)}" font-family="Helvetica Neue" '
            f'font-size="10.2" fill="#9CA3AF" text-anchor="middle">'
            f'(Sargentos, llave de fuerza, nivel y futuras siluetas a medida)</text>',
        ]
    )
    body.append("  </g>")

    # Layer of all exact Cricut tricolor vinyl paths at 1:1 scale
    # For MoKo box (05), Zone 1 (wood topper) goes behind the box; Zones 2 & 3 go ON TOP of the plastic box!
    moko_protrusion = float(
        cfg["parameterized_accessories"]["moko_magnetic_box"]["topper_protrusion_above_mm"]
    )
    moko_front_overlay_paths: list[str] = []

    body.append('  <g id="layer_vinyl_silhouettes">')
    for item in cfg["vinyl_items"]:
        item_id = str(item["id"])
        meta = silhouettes_meta[item_id]
        px = panel_offsets[str(item["panel_id"])] + float(item["x_mm"])
        py = oy + float(item["y_mm"])
        body.append(f'    <g id="preview_{xml_escape(item_id)}">')
        for d, fill_rule, path_fill in _extract_cricut_paths(meta["cricut_svg"]):
            tx_d = translate_path_d(d, px, py, decimals=2)
            path_tag = (
                f'      <path fill="{xml_escape(path_fill)}" fill-rule="{fill_rule}" stroke="none" d="{tx_d}"/>'
            )
            if item_id == "05_fondo_caja_moko":
                _, by0, _, by1 = path_d_bbox(d)
                if (by0 + by1) / 2.0 >= moko_protrusion + 0.5:
                    moko_front_overlay_paths.append(path_tag)
                    continue
            body.append(path_tag)
        body.append("    </g>")
    body.append("  </g>")

    # Layer of physical hardware (toggleable in HTML viewer!)
    body.append('  <g id="layer_physical_hardware">')
    for hw in cfg["hardware_placement"]:
        pid = str(hw["panel_id"])
        body.append(_render_hardware_svg(hw, cfg, panel_offsets[pid], oy))
    # Optional anti-swing stabilizer neodymium magnets (Bolsa D) on saw & caulking gun
    zalati = cfg["parameterized_accessories"].get("zalati_neodymium_magnets", {})
    mag_r = float(zalati.get("diameter_mm", 16.0)) / 2.0
    for smag in zalati.get("stabilizer_magnets_example", []):
        mx = panel_offsets[str(smag["panel_id"])] + float(smag["cx_mm"])
        my = oy + float(smag["cy_mm"])
        lbl_w = len(smag["label"]) * 4.5 + 8.0
        body.extend(
            [
                f'    <g id="{xml_escape(smag["id"])}" class="hardware-item">',
                f'      <circle cx="{fmt(mx)}" cy="{fmt(my)}" r="{fmt(mag_r)}" fill="#16181A" fill-opacity="0.88" stroke="#F4B41A" stroke-width="1.3" stroke-dasharray="3 2"/>',
                f'      <circle cx="{fmt(mx)}" cy="{fmt(my)}" r="2.2" fill="#9CA3AF"/>',
                f'      <rect x="{fmt(mx - lbl_w / 2.0)}" y="{fmt(my + mag_r + 2.5)}" width="{fmt(lbl_w)}" height="11.5" rx="2.5" fill="#16181A" fill-opacity="0.90"/>',
                f'      <text x="{fmt(mx)}" y="{fmt(my + mag_r + 11)}" font-family="Helvetica Neue" font-weight="bold" '
                f'font-size="7.8" fill="#F4F4F0" text-anchor="middle">{xml_escape(smag["label"])}</text>',
                "    </g>",
            ]
        )
    body.append("  </g>")

    # Overlay layer for MoKo Zones 2 & 3 applied directly onto the front plastic faces
    if moko_front_overlay_paths:
        body.append('  <g id="layer_moko_front_vinyls">')
        body.extend(moko_front_overlay_paths)
        body.append("  </g>")

    # Bottom technical footnote bar
    body.append(
        f'  <text x="{fmt(ox)}" y="{fmt(canvas_h - 18)}" font-family="Helvetica Neue" font-size="12" fill="#4B5563">'
        f'Melamina Gris Gu ({gris_gu}) · Espesor {panels_cfg["thickness_mm"]:.0f} mm · '
        f'16 tapatornillos Ø {wall_holes["screw_cap_diameter_mm"]:.0f} mm a {inset_x:.0f} mm de los cantos · '
        f'Separación pared {wall_holes["back_spacer_thickness_mm"]:.0f} mm · '
        f'Juntas entre paneles {gap:.0f} mm</text>'
    )

    svg_str = build_svg_document(canvas_w, canvas_h, body)
    svg_path = preview_dir / "plano_general_4_paneles.svg"
    png_path = preview_dir / "plano_general_4_paneles.png"
    svg_path.write_text(svg_str, encoding="utf-8")
    render_svg_to_png(svg_path, png_path, width_px=2400)
    return svg_path, png_path, svg_str


def generate_catalog_preview(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    preview_dir: Path,
) -> tuple[Path, Path, str]:
    """Generate visual audit grid `catalogo_siluetas.svg` and `.png` (`w=2200`)."""
    items = cfg["vinyl_items"]
    cols = 4 if len(items) == 16 else 3
    rows = (len(items) + cols - 1) // cols

    card_w = 360.0
    card_h = 270.0
    gap_x = 22.0
    gap_y = 22.0
    pad_x = 34.0
    pad_top = 104.0
    pad_bottom = 34.0

    canvas_w = pad_x * 2 + cols * card_w + (cols - 1) * gap_x
    canvas_h = pad_top + pad_bottom + rows * card_h + (rows - 1) * gap_y
    gris_gu = str(cfg["palette"]["melamine_gris_gu"]["hex"])

    body: list[str] = [
        f'  <rect x="0" y="0" width="{fmt(canvas_w)}" height="{fmt(canvas_h)}" fill="#EEF0F3"/>',
        f'  <rect x="0" y="0" width="{fmt(canvas_w)}" height="78" fill="#2B2E31"/>',
        f'  <rect x="0" y="74" width="{fmt(canvas_w)}" height="4" fill="#F4B41A"/>',
        f'  <text x="{fmt(pad_x)}" y="38" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" '
        f'font-size="30" letter-spacing="1.4" fill="#F4F4F0">'
        f'CATÁLOGO DE LAS {len(items)} PIEZAS DE VINILO — AUDITORÍA VECTORIAL 1:1</text>',
        f'  <text x="{fmt(pad_x)}" y="61" font-family="Helvetica Neue" font-size="13" fill="#D1D5DB">'
        f'Curvas puras Cricut sobre melamina Gris Gu ({gris_gu}) · Puentes >= 2,2 mm · '
        f'Letras >= 13 mm en DIN Condensed Bold · Pelado fácil</text>',
    ]

    for idx, item in enumerate(items):
        r = idx // cols
        c = idx % cols
        cx0 = pad_x + c * (card_w + gap_x)
        cy0 = pad_top + r * (card_h + gap_y)

        item_id = str(item["id"])
        meta = silhouettes_meta[item_id]
        w_mm = float(meta["width_mm"])
        h_mm = float(meta["height_mm"])
        fill = str(meta["fill"])
        color_short = str(cfg["palette"][item["color_key"]]["name"]).split(" (")[0]
        num_badge = item_id.split("_", 1)[0]

        # Card shell
        body.append(
            f'  <rect x="{fmt(cx0)}" y="{fmt(cy0)}" width="{fmt(card_w)}" height="{fmt(card_h)}" '
            f'rx="8" fill="#FFFFFF" stroke="#D1D5DB" stroke-width="1.2"/>'
        )
        # Header strip
        body.append(
            f'  <rect x="{fmt(cx0)}" y="{fmt(cy0)}" width="{fmt(card_w)}" height="36" '
            f'rx="8" fill="#1F2225"/>'
        )
        body.append(
            f'  <rect x="{fmt(cx0)}" y="{fmt(cy0 + 26)}" width="{fmt(card_w)}" height="10" fill="#1F2225"/>'
        )
        # Index pill
        body.append(
            f'  <rect x="{fmt(cx0 + 10)}" y="{fmt(cy0 + 7)}" width="30" height="22" rx="4" fill="{fill}"/>'
        )
        pill_txt_color = "#1F2225" if item["color_key"] != "vinyl_red_matte" else "#FFFFFF"
        body.append(
            f'  <text x="{fmt(cx0 + 25)}" y="{fmt(cy0 + 23)}" font-family="DIN Condensed" font-weight="bold" '
            f'font-stretch="condensed" font-size="16" fill="{pill_txt_color}" text-anchor="middle">{num_badge}</text>'
        )
        # Piece title
        title_str = str(item["name"])
        if len(title_str) > 36:
            title_str = title_str[:35] + "…"
        body.append(
            f'  <text x="{fmt(cx0 + 48)}" y="{fmt(cy0 + 23)}" font-family="Helvetica Neue" font-weight="bold" '
            f'font-size="12.5" fill="#F9FAFB">{xml_escape(title_str)}</text>'
        )

        # Gris Gu display well
        well_x = cx0 + 10.0
        well_y = cy0 + 44.0
        well_w = card_w - 20.0
        well_h = 178.0
        body.append(
            f'  <rect x="{fmt(well_x)}" y="{fmt(well_y)}" width="{fmt(well_w)}" height="{fmt(well_h)}" '
            f'rx="4" fill="{gris_gu}"/>'
        )
        # Subtle cross-grid lines inside display well
        for gx in range(1, 6):
            lx = well_x + gx * well_w / 6.0
            body.append(
                f'  <line x1="{fmt(lx)}" y1="{fmt(well_y)}" x2="{fmt(lx)}" y2="{fmt(well_y + well_h)}" '
                f'stroke="#FFFFFF" stroke-opacity="0.05" stroke-width="0.8"/>'
            )
        for gy in range(1, 4):
            ly = well_y + gy * well_h / 4.0
            body.append(
                f'  <line x1="{fmt(well_x)}" y1="{fmt(ly)}" x2="{fmt(well_x + well_w)}" y2="{fmt(ly)}" '
                f'stroke="#FFFFFF" stroke-opacity="0.05" stroke-width="0.8"/>'
            )

        # Scale silhouette proportionally to fit cleanly inside well with 16 px margin
        avail_w = well_w - 28.0
        avail_h = well_h - 24.0
        scale = min(avail_w / max(1.0, w_mm), avail_h / max(1.0, h_mm))
        draw_w = w_mm * scale
        draw_h = h_mm * scale
        dx = well_x + (well_w - draw_w) / 2.0
        dy = well_y + (well_h - draw_h) / 2.0

        body.append(
            f'  <g transform="translate({fmt(dx)}, {fmt(dy)}) scale({fmt(scale, 5)})">'
        )
        for d, fill_rule, path_fill in _extract_cricut_paths(meta["cricut_svg"]):
            body.append(
                f'    <path fill="{xml_escape(path_fill)}" fill-rule="{fill_rule}" stroke="none" d="{d}"/>'
            )
        body.append("  </g>")

        # Footer metadata
        foot_y = cy0 + card_h - 28.0
        body.append(
            f'  <text x="{fmt(cx0 + 12)}" y="{fmt(foot_y + 4)}" font-family="Menlo, monospace" '
            f'font-size="10" fill="#374151">{xml_escape(item["filename"])}</text>'
        )
        body.append(
            f'  <text x="{fmt(cx0 + card_w - 12)}" y="{fmt(foot_y + 4)}" font-family="Helvetica Neue" '
            f'font-weight="bold" font-size="10.5" fill="#111827" text-anchor="end">'
            f'{w_mm:.1f} × {h_mm:.1f} mm</text>'
        )

        # Tag line (all vinyl colors present + modular/preinstalled badge)
        item_cks = _item_color_keys(cfg, meta["cricut_svg"])
        short_c = {
            "vinyl_maize_yellow_matte": "Amarillo",
            "vinyl_white_matte": "Blanco",
            "vinyl_red_matte": "Rojo",
        }
        if len(item_cks) == 3:
            color_label = "Tricolor"
        else:
            color_label = " + ".join(short_c[ck] for ck in item_cks)

        if not item.get("include_in_cricut_sheet", True):
            tag = "Bajo demanda (Vale)"
        elif item.get("preinstalled"):
            tag = "Preinstalado"
        elif item.get("parameterized_from"):
            tag = "Paramétrico MoKo"
        elif item.get("layered_multicolor"):
            tag = "Bicapa"
        elif item_id[:2] in ("04", "12", "14", "15"):
            tag = "Modular"
        else:
            tag = "Pack inicial"
        swatch_x = cx0 + 16.0
        for ck in item_cks:
            sw_hex = str(cfg["palette"][ck]["hex"])
            body.append(
                f'  <circle cx="{fmt(swatch_x)}" cy="{fmt(foot_y + 18)}" r="4" fill="{sw_hex}" stroke="#9CA3AF" stroke-width="0.6"/>'
            )
            swatch_x += 10.5
        body.append(
            f'  <text x="{fmt(swatch_x + 2.0)}" y="{fmt(foot_y + 21.5)}" font-family="Helvetica Neue" '
            f'font-size="9.5" fill="#6B7280">{xml_escape(color_label)} · {xml_escape(tag)}</text>'
        )
        body.append(
            f'  <text x="{fmt(cx0 + card_w - 12)}" y="{fmt(foot_y + 21.5)}" font-family="Helvetica Neue" '
            f'font-size="9.5" fill="#6B7280" text-anchor="end">'
            f'({w_mm / 10:.1f} × {h_mm / 10:.1f} cm)</text>'
        )

    svg_str = build_svg_document(canvas_w, canvas_h, body)
    svg_path = preview_dir / "catalogo_siluetas.svg"
    png_path = preview_dir / "catalogo_siluetas.png"
    svg_path.write_text(svg_str, encoding="utf-8")
    render_svg_to_png(svg_path, png_path, width_px=2200)
    return svg_path, png_path, svg_str


def generate_nesting_preview(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    nesting_info: dict[str, Any],
    preview_dir: Path,
) -> tuple[Path, Path, str]:
    """Generate visual roll-utilization diagram `nesting_cricut_preview.svg` & `.png`."""
    cricut = cfg["cricut"]
    roll_w = float(cricut["roll_width_mm"])     # 330 mm
    roll_l = float(cricut["roll_length_mm"])    # 1520 mm
    safe_w = float(cricut["safe_nesting_width_mm"])  # 290 mm
    margin_side = (roll_w - safe_w) / 2.0       # 20 mm each side

    # Display 3 rolls side-by-side at 1:1 mm coordinates (scaled cleanly in PNG)
    roll_gap = 90.0
    pad_x = 80.0
    pad_top = 195.0
    pad_bottom = 95.0

    canvas_w = pad_x * 2 + 3 * roll_w + 2 * roll_gap
    canvas_h = pad_top + roll_l + pad_bottom

    body: list[str] = [
        f'  <rect x="0" y="0" width="{fmt(canvas_w)}" height="{fmt(canvas_h)}" fill="#EEF0F3"/>',
        f'  <rect x="0" y="0" width="{fmt(canvas_w)}" height="106" fill="#2B2E31"/>',
        f'  <rect x="0" y="102" width="{fmt(canvas_w)}" height="5" fill="#F4B41A"/>',
        f'  <text x="{fmt(pad_x)}" y="48" font-family="DIN Condensed" font-weight="bold" font-stretch="condensed" '
        f'font-size="40" letter-spacing="1.8" fill="#F4F4F0">'
        f'APROVECHAMIENTO SMART VINYL CRICUT MAKER 3 (33 × 152 cm)</text>',
        f'  <text x="{fmt(pad_x)}" y="80" font-family="Helvetica Neue" font-size="16" fill="#D1D5DB">'
        f'Corte inicial ({sum(1 for it in cfg["vinyl_items"] if it.get("include_in_cricut_sheet", True))} piezas) · '
        f'Franja útil {safe_w:.0f} mm · Canales tijera >= {cricut["scissor_channel_gap_mm"]:.0f} mm · '
        f'Sierra, pistola, cúters y Allen reservados bajo demanda</text>',
    ]

    sheet_order = ["corte_rojo.svg", "corte_blanco.svg", "corte_amarillo_maiz.svg"]
    for idx, fname in enumerate(sheet_order):
        sh = nesting_info["sheets"][fname]
        rx0 = pad_x + idx * (roll_w + roll_gap)
        ry0 = pad_top
        fill_hex = str(sh["fill_hex"])
        used_w = float(sh["width_mm"])
        used_h = float(sh["height_mm"])
        spare_h = max(0.0, roll_l - used_h)
        pct = 100.0 * used_h / roll_l

        # Roll header info
        body.append(
            f'  <text x="{fmt(rx0 + roll_w / 2)}" y="{fmt(ry0 - 52)}" font-family="DIN Condensed" '
            f'font-weight="bold" font-stretch="condensed" font-size="28" fill="#1F2937" text-anchor="middle">'
            f'{xml_escape(fname.upper())}</text>'
        )
        body.append(
            f'  <text x="{fmt(rx0 + roll_w / 2)}" y="{fmt(ry0 - 26)}" font-family="Helvetica Neue" '
            f'font-weight="bold" font-size="14" fill="#374151" text-anchor="middle">'
            f'Corte: {used_w:.0f} × {used_h:.0f} mm ({used_w / 10:.1f} × {used_h / 10:.1f} cm · {pct:.0f}% del rollo)</text>'
        )

        # Full 330 x 1520 mm Smart Vinyl roll backing (dark slate for crisp contrast on all 3 colors)
        body.append(
            f'  <rect x="{fmt(rx0)}" y="{fmt(ry0)}" width="{fmt(roll_w)}" height="{fmt(roll_l)}" '
            f'rx="6" fill="#23262A" stroke="#111315" stroke-width="2.2"/>'
        )
        # Side roller-grip margins (20 mm left & right)
        body.append(
            f'  <rect x="{fmt(rx0)}" y="{fmt(ry0)}" width="{fmt(margin_side)}" height="{fmt(roll_l)}" '
            f'fill="#191B1E" fill-opacity="0.75"/>'
        )
        body.append(
            f'  <rect x="{fmt(rx0 + roll_w - margin_side)}" y="{fmt(ry0)}" width="{fmt(margin_side)}" height="{fmt(roll_l)}" '
            f'fill="#191B1E" fill-opacity="0.75"/>'
        )

        # Safe 290 mm cutting zone dashed rails
        safe_x0 = rx0 + margin_side
        body.append(
            f'  <rect x="{fmt(safe_x0)}" y="{fmt(ry0)}" width="{fmt(safe_w)}" height="{fmt(roll_l)}" '
            f'fill="none" stroke="#6B7280" stroke-width="1.4" stroke-dasharray="10 6"/>'
        )

        # Active cut sheet area highlight (16 mm top visual header inside preview roll so row-1 badges sit cleanly above)
        top_pad = 16.0
        sheet_x0 = safe_x0 + (safe_w - used_w) / 2.0
        sheet_y0 = ry0 + top_pad
        body.append(
            f'  <rect x="{fmt(sheet_x0 - 2)}" y="{fmt(sheet_y0 - 2)}" width="{fmt(used_w + 4)}" height="{fmt(used_h + 4)}" '
            f'fill="#2D3136" stroke="{fill_hex}" stroke-opacity="0.65" stroke-width="1.8"/>'
        )

        # Render each nested sub-piece directly from its tight-cropped Cricut paths
        for pl in sh["placements"]:
            px = sheet_x0 + float(pl["x_mm"])
            py = sheet_y0 + float(pl["y_mm"])
            pw = float(pl["placed_w_mm"])
            ph = float(pl["placed_h_mm"])
            rot = bool(pl["rotated_90"])

            # Scissor-channel bounding box preview (ONLY in preview, never in cutting SVG!)
            body.append(
                f'  <rect x="{fmt(px - 2)}" y="{fmt(py - 2)}" width="{fmt(pw + 4)}" height="{fmt(ph + 4)}" '
                f'rx="2.5" fill="none" stroke="#9CA3AF" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="5 4"/>'
            )

            for d, fill_rule in pl["paths"]:
                tx_d = translate_path_d(d, sheet_x0, sheet_y0, decimals=2)
                body.append(
                    f'  <path fill="{xml_escape(fill_hex)}" fill-rule="{fill_rule}" stroke="none" d="{tx_d}"/>'
                )

            # Compact identifier pill placed strictly ABOVE the artwork (bottom at py - 2.0 mm,
            # mathematically guaranteed never to cover any letter or accent like Ó in HORMIGÓN).
            code = str(pl["badge_code"]) + (" ↻" if rot else "")
            pill_h = 8.4
            pill_w = max(14.0, len(code) * 4.3 + 5.5)
            pill_x = max(safe_x0 + 1.0, min(px, safe_x0 + safe_w - pill_w - 1.0))
            pill_y = py - pill_h - 2.0
            body.append(
                f'  <rect x="{fmt(pill_x)}" y="{fmt(pill_y)}" width="{fmt(pill_w)}" height="{fmt(pill_h)}" '
                f'rx="2.0" fill="#111315" stroke="#6B7280" stroke-width="0.6"/>'
            )
            body.append(
                f'  <text x="{fmt(pill_x + pill_w / 2.0)}" y="{fmt(pill_y + 6.4)}" font-family="Helvetica Neue" '
                f'font-weight="bold" font-size="6.7" fill="#F9FAFB" text-anchor="middle">{xml_escape(code)}</text>'
            )

        # Spare vinyl band at bottom of roll
        actual_spare_h = max(0.0, roll_l - (top_pad + used_h))
        if actual_spare_h > 40.0:
            sp_y = sheet_y0 + used_h
            body.append(
                f'  <rect x="{fmt(safe_x0 + 4)}" y="{fmt(sp_y + 8)}" width="{fmt(safe_w - 8)}" height="{fmt(actual_spare_h - 14)}" '
                f'rx="6" fill="#10B981" fill-opacity="0.12" stroke="#10B981" stroke-opacity="0.7" '
                f'stroke-width="1.6" stroke-dasharray="10 6"/>'
            )
            mid_sp = sp_y + actual_spare_h / 2.0
            body.append(
                f'  <text x="{fmt(rx0 + roll_w / 2)}" y="{fmt(mid_sp - 8)}" font-family="DIN Condensed" '
                f'font-weight="bold" font-stretch="condensed" font-size="24" fill="#34D399" text-anchor="middle">'
                f'SOBRANTE LIBRE: {spare_h / 10:.1f} cm</text>'
            )
            body.append(
                f'  <text x="{fmt(rx0 + roll_w / 2)}" y="{fmt(mid_sp + 16)}" font-family="Helvetica Neue" '
                f'font-size="12.5" fill="#D1FAE5" text-anchor="middle">'
                f'Disponible para futuras siluetas a medida</text>'
            )

        # Roll bottom caption
        body.append(
            f'  <text x="{fmt(rx0 + roll_w / 2)}" y="{fmt(ry0 + roll_l + 32)}" font-family="Helvetica Neue" '
            f'font-weight="bold" font-size="14" fill="#1F2937" text-anchor="middle">'
            f'Rollo {roll_w / 10:.0f} × {roll_l / 10:.0f} cm · {len(sh["placements"])} sub-pieza(s)</text>'
        )

    svg_str = build_svg_document(canvas_w, canvas_h, body)
    svg_path = preview_dir / "nesting_cricut_preview.svg"
    png_path = preview_dir / "nesting_cricut_preview.png"
    svg_path.write_text(svg_str, encoding="utf-8")
    render_svg_to_png(svg_path, png_path, width_px=2000)
    return svg_path, png_path, svg_str


def _strip_xml_decl(svg_str: str) -> str:
    if svg_str.startswith("<?xml"):
        idx = svg_str.find("?>")
        if idx != -1:
            return svg_str[idx + 2 :].lstrip()
    return svg_str


def generate_html_preview(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    nesting_info: dict[str, Any],
    plan_svg: str,
    catalog_svg: str,
    nesting_svg: str,
    preview_dir: Path,
) -> Path:
    """Generate self-contained interactive Spanish HTML preview dashboard."""
    panels = cfg["panels"]
    moko = cfg["parameterized_accessories"]["moko_magnetic_box"]
    yeabett = cfg["parameterized_accessories"]["yeabett_drill_holder"]
    parfco = cfg["parameterized_accessories"]["parfco_screwdriver_holder"]

    rows_html: list[str] = []
    short_c = {
        "vinyl_maize_yellow_matte": "Amarillo",
        "vinyl_white_matte": "Blanco",
        "vinyl_red_matte": "Rojo",
    }
    for item in cfg["vinyl_items"]:
        meta = silhouettes_meta[str(item["id"])]
        cks = _item_color_keys(cfg, meta["cricut_svg"])
        swatches = "".join(
            f'<span class="swatch" style="background:{cfg["palette"][ck]["hex"]};"></span>'
            for ck in cks
        )
        color_name = " + ".join(short_c[ck] for ck in cks)
        bx0, by0, bx1, by1 = svg_tight_bbox(meta["cricut_svg"])
        tw_cm, th_cm = (bx1 - bx0) / 10.0, (by1 - by0) / 10.0
        cut_status = "Corte inicial" if item.get("include_in_cricut_sheet", True) else "Bajo demanda"
        rows_html.append(
            f"""<tr>
              <td><code>{xml_escape(item["filename"])}</code></td>
              <td>{xml_escape(item["name"])}</td>
              <td>{swatches}{xml_escape(color_name)}</td>
              <td class="center">{cut_status}</td>
              <td class="num">{float(meta["width_mm"]):.1f} × {float(meta["height_mm"]):.1f} mm</td>
              <td class="num"><strong>{tw_cm:.2f} × {th_cm:.2f} cm</strong></td>
            </tr>"""
        )

    sheets_cards: list[str] = []
    for fname in ["corte_rojo.svg", "corte_blanco.svg", "corte_amarillo_maiz.svg"]:
        sh = nesting_info["sheets"][fname]
        sheets_cards.append(
            f"""<div class="stat-card">
              <div class="stat-label"><span class="swatch" style="background:{sh["fill_hex"]};"></span>{xml_escape(fname)}</div>
              <div class="stat-value">{sh["width_mm"] / 10:.2f} × {sh["height_mm"] / 10:.2f} cm</div>
              <div class="stat-sub">{len(sh["placements"])} sub-pieza(s) · Sobrante libre: <strong>{sh["spare_length_mm"] / 10:.1f} cm</strong></div>
            </div>"""
        )

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Vista Previa 1:1 — EL TALLER DE CARLOS</title>
  <style>
    :root {{
      --gris-gu: #2B2E31;
      --rojo: #D62828;
      --blanco: #F4F4F0;
      --amarillo: #F4B41A;
      --bg: #F3F4F6;
      --card: #FFFFFF;
      --text: #1F2937;
      --muted: #6B7280;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Helvetica Neue", -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    header {{
      background: var(--gris-gu);
      color: var(--blanco);
      border-bottom: 5px solid var(--amarillo);
      padding: 26px 32px;
    }}
    .brand-top {{
      color: var(--rojo);
      font-weight: 800;
      letter-spacing: 2.5px;
      font-size: 13px;
      text-transform: uppercase;
    }}
    header h1 {{
      margin: 4px 0 6px;
      font-size: 32px;
      letter-spacing: 1.5px;
    }}
    header p {{
      margin: 0;
      color: #D1D5DB;
      max-width: 960px;
      font-size: 14.5px;
    }}
    main {{
      max-width: 1440px;
      margin: 0 auto;
      padding: 24px 28px 56px;
    }}
    .notice {{
      background: #FFFBEB;
      border-left: 5px solid var(--amarillo);
      border-radius: 6px;
      padding: 14px 18px;
      margin-bottom: 24px;
      font-size: 14px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }}
    .notice strong {{ color: #92400E; }}
    section {{
      background: var(--card);
      border-radius: 10px;
      padding: 22px 24px;
      margin-bottom: 26px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    }}
    .section-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
      border-bottom: 1px solid #E5E7EB;
      padding-bottom: 12px;
    }}
    .section-head h2 {{
      margin: 0;
      font-size: 20px;
      color: var(--gris-gu);
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    button {{
      border: 1px solid #D1D5DB;
      background: #F9FAFB;
      color: var(--text);
      padding: 8px 14px;
      border-radius: 6px;
      font-weight: 600;
      font-size: 13px;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    button:hover {{ background: #E5E7EB; }}
    button.primary {{
      background: var(--gris-gu);
      color: var(--blanco);
      border-color: var(--gris-gu);
    }}
    button.primary.active {{
      background: var(--amarillo);
      color: #111827;
      border-color: var(--amarillo);
    }}
    .svg-viewport {{
      overflow: auto;
      border: 1px solid #E5E7EB;
      border-radius: 8px;
      background: #EEF0F3;
      padding: 10px;
      text-align: center;
    }}
    .svg-viewport svg {{
      height: auto;
      max-width: 100%;
      transition: width 0.2s ease;
    }}
    .hardware-hidden #layer_physical_hardware {{
      opacity: 0.06;
      pointer-events: none;
    }}
    #layer_physical_hardware {{
      transition: opacity 0.25s ease;
    }}
    .stats-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }}
    .stat-card {{
      background: #F9FAFB;
      border: 1px solid #E5E7EB;
      border-radius: 8px;
      padding: 14px 16px;
    }}
    .stat-label {{
      font-size: 12.5px;
      color: var(--muted);
      font-weight: 600;
      text-transform: uppercase;
    }}
    .stat-value {{
      font-size: 22px;
      font-weight: 800;
      color: var(--gris-gu);
      margin: 4px 0;
    }}
    .stat-sub {{
      font-size: 12.5px;
      color: var(--muted);
    }}
    .swatch {{
      display: inline-block;
      width: 12px;
      height: 12px;
      border-radius: 3px;
      border: 1px solid rgba(0,0,0,0.25);
      margin-right: 6px;
      vertical-align: -1px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13.5px;
    }}
    th, td {{
      padding: 9px 10px;
      border-bottom: 1px solid #E5E7EB;
      text-align: left;
    }}
    th {{
      background: #F9FAFB;
      color: var(--gris-gu);
      font-weight: 700;
    }}
    td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    td.center {{ text-align: center; }}
    code {{
      font-family: Menlo, Consolas, monospace;
      font-size: 12px;
      background: #F3F4F6;
      padding: 2px 5px;
      border-radius: 4px;
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand-top">Fase 1 · Revisión de Diseño Industrial y Corte Cricut Maker 3</div>
    <h1>EL TALLER DE CARLOS — Vista Previa Escala 1:1</h1>
    <p>{xml_escape(cfg["project"]["layout_disclaimer"])}</p>
  </header>

  <main>
    <div class="notice">
      <strong>Nota importante sobre la distribución:</strong> El alzado general de los 4 paneles es una
      <strong>propuesta orientativa a modo de ejemplo</strong>. Solo el rótulo «EL TALLER DE CARLOS» va preinstalado;
      Carlos recibirá los 4 tableros sin taladrar y todos los soportes y vinilos sueltos para organizar su taller libremente.
    </div>

    <section>
      <div class="section-head">
        <h2>1. Propuesta Orientativa de Distribución — 4 Paneles ({panels["total_width_mm"] / 10:.1f} × {panels["height_mm"] / 10:.1f} cm)</h2>
        <div class="controls">
          <button id="toggleHwBtn" class="primary active" onclick="toggleHardware()">Ocultar accesorios físicos (ver vinilos debajo)</button>
          <button onclick="setPlanZoom('100%')">Ajustar</button>
          <button onclick="setPlanZoom('140%')">Zoom 140%</button>
          <button onclick="setPlanZoom('190%')">Zoom 190%</button>
        </div>
      </div>
      <div id="planViewport" class="svg-viewport">
        {_strip_xml_decl(plan_svg)}
      </div>
    </section>

    <section>
      <div class="section-head">
        <h2>2. Catálogo de las {len(cfg["vinyl_items"])} Siluetas y Etiquetas de Vinilo</h2>
        <span style="font-size:13px;color:#6B7280;">Curvas puras Cricut · Puentes >= 2,2 mm · Letras >= 13 mm</span>
      </div>
      <div class="svg-viewport">
        {_strip_xml_decl(catalog_svg)}
      </div>
    </section>

    <section>
      <div class="section-head">
        <h2>3. Anidado Smart Vinyl (Cricut Maker 3 · Rollos 33 × 152 cm)</h2>
        <span style="font-size:13px;color:#6B7280;">Canales rectos de corte con tijera >= {cfg["cricut"]["scissor_channel_gap_mm"]:.0f} mm</span>
      </div>
      <div class="stats-grid">
        {"".join(sheets_cards)}
      </div>
      <div class="svg-viewport">
        {_strip_xml_decl(nesting_svg)}
      </div>
    </section>

    <section>
      <div class="section-head">
        <h2>4. Resumen Paramétrico (`config.json`) y Tabla de Medidas 1:1</h2>
      </div>
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">4 Tableros Melamina Gris Gu</div>
          <div class="stat-value">{panels["width_mm"]:.0f} × {panels["height_mm"]:.0f} × {panels["thickness_mm"]:.0f} mm</div>
          <div class="stat-sub">Total con 3 juntas de {panels["gap_between_panels_mm"]:.0f} mm: <strong>{panels["total_width_mm"]:.0f} × {panels["height_mm"]:.0f} mm</strong></div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Caja Magnética MoKo (Paramétrica)</div>
          <div class="stat-value">{moko["width_mm"]:.0f} × {moko["height_mm"]:.0f} mm</div>
          <div class="stat-sub">Vinilo <code>05_fondo_caja_moko</code>: <strong>{silhouettes_meta["05_fondo_caja_moko"]["width_mm"]:.0f} × {silhouettes_meta["05_fondo_caja_moko"]["height_mm"]:.0f} mm</strong></div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Soporte Taladros Yeabett</div>
          <div class="stat-value">{yeabett["width_mm"]:.0f} × {yeabett["height_mm"]:.0f} mm</div>
          <div class="stat-sub">Margen lateral: <strong>{yeabett["side_margin_mm"]:.1f} mm</strong> · Reserva superior: {yeabett["top_clearance_mm"]:.0f} mm</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Portadestornilladores PARFCO</div>
          <div class="stat-value">{parfco["width_mm"]:.0f} × {parfco["height_mm"]:.0f} mm</div>
          <div class="stat-sub">{parfco["holes_count"]} orificios · Tornillería corta máx. 15–16 mm</div>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>Archivo SVG</th>
            <th>Pieza</th>
            <th>Colores Smart Vinyl</th>
            <th style="text-align:center;">Estado Cricut</th>
            <th style="text-align:right;">Lienzo (mm)</th>
            <th style="text-align:right;">Cricut Design Space (cm)</th>
          </tr>
        </thead>
        <tbody>
          {"".join(rows_html)}
        </tbody>
      </table>
    </section>
  </main>

  <script>
    let hwVisible = true;
    function toggleHardware() {{
      hwVisible = !hwVisible;
      const vp = document.getElementById("planViewport");
      const btn = document.getElementById("toggleHwBtn");
      if (hwVisible) {{
        vp.classList.remove("hardware-hidden");
        btn.classList.add("active");
        btn.textContent = "Ocultar accesorios físicos (ver vinilos debajo)";
      }} else {{
        vp.classList.add("hardware-hidden");
        btn.classList.remove("active");
        btn.textContent = "Mostrar accesorios físicos sobre los vinilos";
      }}
    }}
    function setPlanZoom(pct) {{
      const svg = document.querySelector("#planViewport svg");
      if (svg) {{
        svg.style.maxWidth = pct === "100%" ? "100%" : "none";
        svg.style.width = pct;
      }}
    }}
  </script>
</body>
</html>
"""
    html_path = preview_dir / "preview_taller_carlos.html"
    html_path.write_text(html, encoding="utf-8")
    return html_path


def generate_all_previews(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    nesting_info: dict[str, Any],
    preview_dir: Path,
) -> dict[str, Path]:
    """Generate all Phase 1 preview SVGs, PNGs, and interactive HTML."""
    preview_dir.mkdir(parents=True, exist_ok=True)
    plan_svg_p, plan_png_p, plan_svg = generate_general_plan_preview(
        cfg, silhouettes_meta, preview_dir
    )
    cat_svg_p, cat_png_p, cat_svg = generate_catalog_preview(
        cfg, silhouettes_meta, preview_dir
    )
    nest_svg_p, nest_png_p, nest_svg = generate_nesting_preview(
        cfg, silhouettes_meta, nesting_info, preview_dir
    )
    html_p = generate_html_preview(
        cfg, silhouettes_meta, nesting_info, plan_svg, cat_svg, nest_svg, preview_dir
    )
    return {
        "plano_svg": plan_svg_p,
        "plano_png": plan_png_p,
        "catalogo_svg": cat_svg_p,
        "catalogo_png": cat_png_p,
        "nesting_svg": nest_svg_p,
        "nesting_png": nest_png_p,
        "html": html_p,
    }

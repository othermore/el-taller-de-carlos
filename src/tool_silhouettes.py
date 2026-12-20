"""Parametric industrial silhouette builders for all 15 vinyl pieces.

Each builder is registered in `SILHOUETTE_BUILDERS[item_id]` so future custom
tool silhouettes (when Carlos redeems his voucher) can be added cleanly by
registering a single builder function and adding one entry in `config.json`.

All editable SVGs:
- Use exact millimeter coordinates (`width="{W:.2f}mm" height="{H:.2f}mm"`).
- Have 100% transparent background.
- Use closed filled contours (`stroke="none"`, `fill-rule="evenodd"` for holes).
- Maintain weeding safety rules (min bridge >= 2.2 mm, min text >= 13.0 mm).
- Never overlap positive shapes (preventing destructive double-cuts on Cricut).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

from svg_primitives import (
    build_svg_document,
    cap_height_to_font_size,
    capsule_path,
    chamfered_rect_path,
    circle_path,
    convert_editable_svg_to_cricut,
    ellipse_path,
    fmt,
    measure_text_bbox,
    path_element,
    polygon_path,
    rect_path,
    regular_polygon_points,
    rounded_rect_path,
    star_polygon_points,
    text_element,
    transform_points,
)

SilhouetteBuilder = Callable[[dict[str, Any], dict[str, Any], str], str]
SILHOUETTE_BUILDERS: dict[str, SilhouetteBuilder] = {}


def register_silhouette(item_id: str) -> Callable[[SilhouetteBuilder], SilhouetteBuilder]:
    """Decorator registering a parametric vinyl builder by `config.json` item id."""

    def decorator(fn: SilhouetteBuilder) -> SilhouetteBuilder:
        SILHOUETTE_BUILDERS[item_id] = fn
        return fn

    return decorator


def _color_hex(cfg: dict[str, Any], item: dict[str, Any]) -> str:
    return str(cfg["palette"][item["color_key"]]["hex"])


def _label_hex(cfg: dict[str, Any], item: dict[str, Any]) -> str:
    ck = str(item.get("label_color_key") or item["color_key"])
    return str(cfg["palette"][ck]["hex"])


def _palette_hex(cfg: dict[str, Any], color_key: str) -> str:
    return str(cfg["palette"][color_key]["hex"])


def _baseline_for_centered_cap(
    text: str,
    font_size_mm: float,
    target_center_y: float,
    *,
    letter_spacing: float = 0.0,
) -> tuple[float, float, float]:
    """Compute exact baseline `y` so text is vertically centered on `target_center_y`.

    Returns `(baseline_y, rendered_width_mm, rendered_height_mm)`.
    """
    bx0, by0, bx1, by1 = measure_text_bbox(
        text,
        font_size_mm,
        letter_spacing=letter_spacing,
    )
    rendered_w = bx1 - bx0
    rendered_h = by1 - by0
    # Probe was placed at baseline y=200.0
    probe_center_y = (by0 + by1) / 2.0
    baseline_y = target_center_y + (200.0 - probe_center_y)
    return baseline_y, rendered_w, rendered_h


# ---------------------------------------------------------------------------
# 01 & 02 — Preinstalled Header Typography
# ---------------------------------------------------------------------------


@register_silhouette("01_cabecera_el_taller_de")
def build_01_header_top(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build red header «EL TALLER DE» flanked by beveled industrial bars."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    text = str(item.get("text_primary", "EL TALLER DE"))

    cap_h = max(16.0, h - 4.5)
    font_size = cap_height_to_font_size(cap_h)
    letter_spacing = 2.1
    baseline_y, text_w, _ = _baseline_for_centered_cap(
        text, font_size, h / 2.0, letter_spacing=letter_spacing
    )

    gap = 9.0
    bar_w = max(18.0, (w - text_w) / 2.0 - gap)
    bar_h = min(7.4, max(5.6, h * 0.25))
    bar_y0 = (h - bar_h) / 2.0
    bar_y1 = bar_y0 + bar_h
    slant = 3.8

    # Left beveled industrial bar (angled inward tip)
    left_bar = polygon_path(
        [
            (0.0, bar_y0, 1.5),
            (bar_w, bar_y0, 0.8),
            (bar_w - slant, bar_y1, 0.8),
            (0.0, bar_y1, 1.5),
        ]
    )
    # Right beveled industrial bar (mirrored angled inward tip)
    right_bar = polygon_path(
        [
            (w - bar_w + slant, bar_y0, 0.8),
            (w, bar_y0, 1.5),
            (w, bar_y1, 1.5),
            (w - bar_w, bar_y1, 0.8),
        ]
    )

    body = [
        '  <g id="layer_bars">',
        "  " + path_element(f"{left_bar} {right_bar}", fill, elem_id="header_bars"),
        "  </g>",
        '  <g id="layer_labels">',
        "  "
        + text_element(
            w / 2.0,
            baseline_y,
            text,
            font_size,
            fill,
            anchor="middle",
            letter_spacing=letter_spacing,
            elem_id="header_top_text",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


@register_silhouette("02_cabecera_carlos")
def build_02_header_main(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build bold white header «CARLOS» calibrated precisely to 340 x 88 mm."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    text = str(item.get("text_primary", "CARLOS"))

    target_cap = h - 3.0  # 85.0 mm solid letter height inside 88 mm box
    font_size = cap_height_to_font_size(target_cap)

    # Measure natural width at 0 letter spacing and compute ideal spacing
    _, base_w, base_h = _baseline_for_centered_cap(text, font_size, h / 2.0)
    # Fine-tune font_size so rendered height matches target_cap closely
    if base_h > 1e-3:
        font_size *= target_cap / base_h
    _, base_w, _ = _baseline_for_centered_cap(text, font_size, h / 2.0)

    target_w = w - 2.0  # 338 mm inside 340 mm canvas
    num_gaps = max(1, len(text) - 1)
    letter_spacing = max(0.0, (target_w - base_w) / num_gaps)

    # Verify with measured spacing and tweak once if needed
    baseline_y, actual_w, _ = _baseline_for_centered_cap(
        text, font_size, h / 2.0, letter_spacing=letter_spacing
    )
    if actual_w > w - 0.8:
        letter_spacing = max(0.0, letter_spacing - (actual_w - (w - 2.0)) / num_gaps)
        baseline_y, actual_w, _ = _baseline_for_centered_cap(
            text, font_size, h / 2.0, letter_spacing=letter_spacing
        )

    # Note: Pango adds letter-spacing slightly after last glyph in text-anchor middle
    # Compute exact horizontal centering offset from probe
    bx0, _, bx1, _ = measure_text_bbox(
        text, font_size, letter_spacing=letter_spacing
    )
    probe_cx = (bx0 + bx1) / 2.0
    text_x = w / 2.0 + (300.0 - probe_cx)

    body = [
        '  <g id="layer_labels">',
        "  "
        + text_element(
            text_x,
            baseline_y,
            text,
            font_size,
            fill,
            anchor="middle",
            letter_spacing=letter_spacing,
            elem_id="header_main_text",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 03 — Hacksaw (Sierra de Arco)
# ---------------------------------------------------------------------------


@register_silhouette("03_sierra_de_arco")
def build_03_hacksaw(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build vertical industrial hacksaw (bow on top for hanging, handle at bottom)."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    label = str(item.get("label_text", "SIERRA"))

    # Clockwise outer contour: top bow rail + wingnut top-right + vertical toothed blade on right
    # + closed ergonomic pistol-grip handle at bottom + vertical left tubular spine
    outer_pts: list[tuple[float, float, float]] = [
        # Top-left bow curve
        (14.0, 26.0, 10.0),
        (26.0, 12.0, 10.0),
        # Top bow horizontal rail
        (92.0, 12.0, 5.0),
        # Top-right blade tension wingnut protruding up
        (91.0, 2.5, 2.0),
        (100.0, 2.0, 2.0),
        (102.0, 9.5, 1.2),
        (107.0, 9.5, 1.2),
        (109.0, 2.0, 2.0),
        (117.0, 2.5, 2.0),
        (114.0, 15.0, 2.5),
        # Upper blade clamp shoulder
        (112.0, 24.0, 2.0),
        (107.0, 30.0, 1.0),
    ]

    # Coarse industrial saw teeth along right edge of vertical blade (y=36..238)
    # Pitch = 10.0 mm, tooth height = 4.6 mm, flat tips for clean Cricut weeding
    tooth_x_root = 107.0
    tooth_x_tip = 112.0
    y_tooth = 36.0
    while y_tooth <= 236.0:
        outer_pts.append((tooth_x_tip, y_tooth, 0.4))
        outer_pts.append((tooth_x_tip, y_tooth + 2.4, 0.4))
        outer_pts.append((tooth_x_root, y_tooth + 5.2, 0.4))
        outer_pts.append((tooth_x_root, y_tooth + 7.6, 0.4))
        y_tooth += 10.0

    # Bottom ergonomic closed D-handle (easy to grab when hung high on panel)
    outer_pts.extend(
        [
            (108.0, 246.0, 2.0),
            (117.0, 255.0, 5.0),
            (118.0, 304.0, 8.0),
            (102.0, 321.0, 10.0),
            (46.0, 315.0, 10.0),
            (18.0, 302.0, 8.0),
            (12.0, 272.0, 6.0),
        ]
    )

    outer_d = polygon_path(outer_pts, default_radius=2.0)

    # Cutout 1: Spacious ergonomic finger grip hole inside bottom handle (evenodd)
    grip_hole = polygon_path(
        [
            (36.0, 267.0, 6.0),
            (94.0, 265.0, 7.0),
            (98.0, 286.0, 7.0),
            (88.0, 300.0, 7.0),
            (42.0, 297.0, 7.0),
            (33.0, 282.0, 6.0),
        ],
        ccw=True,
    )

    # Cutout 2: Large open bow interior between left spine, top rail, blade, and handle
    bow_hole = polygon_path(
        [
            (27.0, 26.0, 7.0),
            (94.0, 26.0, 4.0),
            (96.0, 34.0, 3.0),
            (96.0, 245.0, 3.0),
            (30.0, 250.0, 6.0),
            (27.0, 238.0, 6.0),
        ],
        ccw=True,
    )

    # Clean horizontal "SIERRA" label centered inside the open bow space (white matte)
    label_fill = _label_hex(cfg, item)
    cap_h = 15.5
    font_size = cap_height_to_font_size(cap_h)
    baseline_y, _, _ = _baseline_for_centered_cap(
        label, font_size, 136.0, letter_spacing=1.5
    )

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{outer_d} {grip_hole} {bow_hole}",
            fill,
            elem_id="hacksaw_body",
        ),
        "  </g>",
        '  <g id="layer_labels">',
        "  "
        + text_element(
            61.5,
            baseline_y,
            label,
            font_size,
            label_fill,
            anchor="middle",
            letter_spacing=1.5,
            elem_id="hacksaw_label",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 04 — Modular Screwdriver Guide (6 independent blocks)
# ---------------------------------------------------------------------------


def _build_screw_tip_badge(tip_name: str, cx: float, cy: float, radius: float) -> str:
    """Build a circular screw-drive badge with an `evenodd` interior drive recess."""
    outer = circle_path(cx, cy, radius)
    name = tip_name.upper()
    if name == "PLANO":
        # Flathead horizontal slot
        slot = capsule_path(cx - radius * 0.72, cy - 1.9, radius * 1.44, 3.8, ccw=True)
        return f"{outer} {slot}"

    if name in ("PH1", "PH2"):
        # Phillips cross (PH2 visibly bolder than PH1)
        arm = radius * (0.62 if name == "PH1" else 0.75)
        half_t = 1.65 if name == "PH1" else 2.15
        cross_pts = [
            (cx - half_t, cy - arm),
            (cx + half_t, cy - arm),
            (cx + half_t, cy - half_t),
            (cx + arm, cy - half_t),
            (cx + arm, cy + half_t),
            (cx + half_t, cy + half_t),
            (cx + half_t, cy + arm),
            (cx - half_t, cy + arm),
            (cx - half_t, cy + half_t),
            (cx - arm, cy + half_t),
            (cx - arm, cy - half_t),
            (cx - half_t, cy - half_t),
        ]
        return f"{outer} {polygon_path(cross_pts, default_radius=0.5, ccw=True)}"

    if name in ("PZ1", "PZ2"):
        # Pozidriv: main cross + 4 shorter 45-degree diagonal ribs
        r_main = radius * (0.66 if name == "PZ1" else 0.76)
        r_diag = radius * (0.50 if name == "PZ1" else 0.58)
        r_in = radius * 0.24
        pts: list[tuple[float, float]] = []
        # 8 arms: angles 0, 45, 90, ...
        for k in range(8):
            ang_deg = k * 45.0
            is_main = k % 2 == 0
            r_tip = r_main if is_main else r_diag
            half_ang = 12.0 if is_main else 8.5
            a0 = math.radians(ang_deg - half_ang)
            a1 = math.radians(ang_deg + half_ang)
            a_mid = math.radians(ang_deg + 22.5)
            pts.append((cx + r_tip * math.cos(a0), cy + r_tip * math.sin(a0)))
            pts.append((cx + r_tip * math.cos(a1), cy + r_tip * math.sin(a1)))
            pts.append((cx + r_in * math.cos(a_mid), cy + r_in * math.sin(a_mid)))
        return f"{outer} {polygon_path(pts, default_radius=0.35, ccw=True)}"

    # TORX (6-lobe star)
    star_pts = star_polygon_points(
        cx, cy, r_outer=radius * 0.70, r_inner=radius * 0.42, lobes=6, angle_offset_deg=-90.0
    )
    return f"{outer} {polygon_path(star_pts, default_radius=1.1, ccw=True)}"


@register_silhouette("04_leyenda_destornilladores")
def build_04_screwdriver_legend(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build 6 independent tricolor screwdriver-tip badges with >= 10 mm scissor separation."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    raw_specs = item.get("tip_specs")
    if raw_specs:
        specs = list(raw_specs)
    else:
        tips = list(item.get("tip_labels", ["PLANO", "PH1", "PH2", "PZ1", "PZ2", "TORX"]))
        specs = [{"label": t, "color_key": item["color_key"]} for t in tips]
    n = len(specs)

    gap = 12.0
    block_w = (w - (n - 1) * gap) / n
    icon_r = 10.5
    icon_cy = 11.2
    cap_h = 14.3
    font_size = cap_height_to_font_size(cap_h)

    icon_paths: list[str] = []
    label_elems: list[str] = []

    for i, spec in enumerate(specs):
        tip = str(spec["label"])
        tip_fill = _palette_hex(cfg, str(spec["color_key"]))
        cx = i * (block_w + gap) + block_w / 2.0
        icon_paths.append(
            "  "
            + path_element(
                _build_screw_tip_badge(tip, cx, icon_cy, icon_r),
                tip_fill,
                elem_id=f"tip_icon_{tip.lower()}",
            )
        )
        baseline_y, _, _ = _baseline_for_centered_cap(
            tip, font_size, h - 7.8, letter_spacing=0.6
        )
        label_elems.append(
            "  "
            + text_element(
                cx,
                baseline_y,
                tip,
                font_size,
                tip_fill,
                anchor="middle",
                letter_spacing=0.6,
                elem_id=f"tip_label_{tip.lower()}",
            )
        )

    body = [
        '  <g id="layer_silhouette">',
        *icon_paths,
        "  </g>",
        '  <g id="layer_labels">',
        *label_elems,
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 05 — Dynamic MoKo Magnetic Box Decorative Topper
# ---------------------------------------------------------------------------


@register_silhouette("05_fondo_caja_moko")
def build_05_moko_box_topper(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build dynamic 3-zone MoKo box vinyl kit matching the real 1/4 + 3/4 divider.

    Real stepped MoKo plastic box (`125 x 120 mm` = `45 mm` upper backplate +
    `75 mm` lower front pocket), divided internally at 1/4 left (`LÁPICES`)
    and 3/4 right (`PEQUEÑAS HERRAMIENTAS`):
      - Zone 1 (`y = 0..49.2 mm`, Yellow on melamine wood): Upper halves of
        the 6 utensils emerging from both compartments + outer rim alignment ticks.
      - Zone 2 (`y = 51.4..92.5 mm`, Yellow on 4.5 cm upper plastic backplate):
        Exact lower continuation of the SAME 6 utensils descending to the pocket
        lip (clean 2.2 mm split at `y = 50.0 mm` along the physical box top edge).
      - Zone 3 (`y = 102.5..162.5 mm`, Yellow + White on 7.5 cm front pocket):
        Divided technical frame with vertical divider at 1/4 (`x = side_ext + 0.25*box_w`),
        vertical white `LÁPICES` (-90 deg) on the 1/4 left cell, and two-line white
        `PEQUEÑAS / HERRAMIENTAS` on the 3/4 right cell.
    """
    moko = cfg["parameterized_accessories"]["moko_magnetic_box"]
    box_w = float(moko["width_mm"])
    box_h = float(moko["height_mm"])
    side_ext = float(moko["topper_side_extension_mm"])
    protrusion = float(moko["topper_protrusion_above_mm"])  # 50.0 mm (box top edge)
    upper_h = float(moko.get("upper_backplate_height_mm", 45.0))
    front_h = float(moko.get("front_pocket_height_mm", 75.0))
    left_ratio = float(moko.get("left_compartment_ratio", 0.25))

    left_label = str(item.get("left_compartment_label", "LÁPICES"))
    right_lines = list(item.get("right_compartment_lines", ["PEQUEÑAS", "HERRAMIENTAS"]))
    label_fill = _label_hex(cfg, item)

    w = box_w + 2.0 * side_ext
    h = protrusion + box_h

    def bx(frac: float) -> float:
        return side_ext + frac * box_w

    div_x = bx(left_ratio)  # 5.0 + 31.25 = 36.25 mm (real 1/4 interior divider)
    y_z1_end = protrusion - 0.8   # 49.2 mm (clean top-of-box seam)
    y_z2_start = protrusion + 1.4  # 51.4 mm (cleanly on upper plastic backplate)
    y_z2_end = protrusion + upper_h - 2.5  # 92.5 mm (2.5 mm above pocket step at 95 mm)

    zone1_paths: list[str] = []
    zone2_paths: list[str] = []

    # Outer lateral alignment ticks at exact box top rim (y = protrusion = 50.0 mm)
    tick_l = rounded_rect_path(0.0, y_z1_end - 3.6, side_ext - 0.6, 3.6, r=0.8)
    tick_r = rounded_rect_path(w - side_ext + 0.6, y_z1_end - 3.6, side_ext - 0.6, 3.6, r=0.8)
    zone1_paths.append(
        "  " + path_element(f"{tick_l} {tick_r}", fill, elem_id="moko_z1_rim_ticks")
    )

    # =========================================================================
    # LEFT 1/4 COMPARTMENT (x = side_ext..div_x): LÁPICES (Pencil + Mechanical Pen)
    # =========================================================================

    # 1) Carpenter Pencil (left of 1/4 compartment, x_c = bx(0.085) ~ 15.6 mm)
    p_cx = bx(0.082)
    pw = 8.4
    p_top = 4.0
    # Upper half on wood (y = 4..49.2): sharp wood cone + graphite tip + upper shaft
    pencil_top_body = polygon_path(
        [
            (p_cx - pw / 2.0, y_z1_end, 0.5),
            (p_cx - pw / 2.0, p_top + 15.0, 0.9),
            (p_cx - 1.8, p_top + 5.6, 0.4),
            (p_cx + 1.8, p_top + 5.6, 0.4),
            (p_cx + pw / 2.0, p_top + 15.0, 0.9),
            (p_cx + pw / 2.0, y_z1_end, 0.5),
        ]
    )
    pencil_top_groove = rounded_rect_path(
        p_cx - 1.2, p_top + 19.5, 2.4, y_z1_end - (p_top + 19.5) - 3.0, r=0.8, ccw=True
    )
    pencil_tip = polygon_path(
        [
            (p_cx, p_top - 1.0, 0.5),
            (p_cx + 1.7, p_top + 3.4, 0.3),
            (p_cx - 1.7, p_top + 3.4, 0.3),
        ]
    )
    zone1_paths.append(
        "  "
        + path_element(
            f"{pencil_top_body} {pencil_top_groove} {pencil_tip}",
            fill,
            elem_id="moko_z1_pencil",
        )
    )
    # Lower half on 4.5 cm plastic backplate (y = 51.4..92.5): exact shaft continuation
    pencil_bot_body = rounded_rect_path(
        p_cx - pw / 2.0, y_z2_start, pw, y_z2_end - y_z2_start, r=0.8
    )
    pencil_bot_groove = rounded_rect_path(
        p_cx - 1.2, y_z2_start + 3.2, 2.4, (y_z2_end - y_z2_start) - 6.4, r=0.8, ccw=True
    )
    zone2_paths.append(
        "  "
        + path_element(
            f"{pencil_bot_body} {pencil_bot_groove}",
            fill,
            elem_id="moko_z2_pencil",
        )
    )

    # 2) Mechanical Pencil / Technical Pen (right of 1/4 compartment, x_c = bx(0.185) ~ 28.1 mm)
    b_cx = bx(0.182)
    bw = 6.0
    b_top = 11.5
    # Upper half: click button + slim body + side pocket clip
    pen_click = rounded_rect_path(b_cx - 1.9, b_top, 3.8, 5.2, r=1.2)
    pen_upper_pts = [
        (b_cx - bw / 2.0, b_top + 7.2, 1.0),
        (b_cx + bw / 2.0, b_top + 7.2, 1.0),
        (b_cx + bw / 2.0 + 3.0, b_top + 9.2, 0.9),
        (b_cx + bw / 2.0 + 3.0, b_top + 30.0, 1.0),
        (b_cx + bw / 2.0 + 1.0, b_top + 30.0, 0.7),
        (b_cx + bw / 2.0 + 1.0, b_top + 12.2, 0.5),
        (b_cx + bw / 2.0, b_top + 12.2, 0.5),
        (b_cx + bw / 2.0, y_z1_end, 0.5),
        (b_cx - bw / 2.0, y_z1_end, 0.5),
    ]
    zone1_paths.append(
        "  "
        + path_element(
            f"{pen_click} {polygon_path(pen_upper_pts)}",
            fill,
            elem_id="moko_z1_pen",
        )
    )
    # Lower half on backplate: matching barrel with grip ring cutout
    pen_lower = rounded_rect_path(
        b_cx - bw / 2.0, y_z2_start, bw, y_z2_end - y_z2_start, r=0.8
    )
    pen_grip_cut = rounded_rect_path(
        b_cx - 1.3, y_z2_start + 14.0, 2.6, 15.0, r=0.8, ccw=True
    )
    zone2_paths.append(
        "  "
        + path_element(
            f"{pen_lower} {pen_grip_cut}",
            fill,
            elem_id="moko_z2_pen",
        )
    )

    # Subtle vertical divider notch on Zone 2 at exact 1/4 divider (x = div_x)
    z2_div_bar = rounded_rect_path(div_x - 1.2, y_z2_start + 3.0, 2.4, (y_z2_end - y_z2_start) - 6.0, r=1.0)
    zone2_paths.append(
        "  " + path_element(z2_div_bar, fill, elem_id="moko_z2_divider_bar")
    )

    # =========================================================================
    # RIGHT 3/4 COMPARTMENT (x = div_x..side_ext+box_w): PEQUEÑAS HERRAMIENTAS
    # (Small Awl/Punzón + Thick Marker + Graduated Steel Ruler + Mini Try-Square)
    # =========================================================================

    # 3) Small Awl / Punzón (x_c = bx(0.355) ~ 49.4 mm)
    a_cx = bx(0.355)
    a_top = 8.0
    # Upper half on wood: sharp tapered steel awl blade + collar ferrule
    awl_upper_pts = [
        (a_cx, a_top, 0.5),
        (a_cx + 2.4, a_top + 28.0, 0.8),
        (a_cx + 4.4, a_top + 31.0, 0.8),
        (a_cx + 4.4, y_z1_end, 0.5),
        (a_cx - 4.4, y_z1_end, 0.5),
        (a_cx - 4.4, a_top + 31.0, 0.8),
        (a_cx - 2.4, a_top + 28.0, 0.8),
    ]
    zone1_paths.append(
        "  "
        + path_element(polygon_path(awl_upper_pts), fill, elem_id="moko_z1_awl")
    )
    # Lower half on 4.5 cm plastic backplate: ergonomic bulbous awl handle
    awl_handle_pts = [
        (a_cx - 4.4, y_z2_start, 0.8),
        (a_cx + 4.4, y_z2_start, 0.8),
        (a_cx + 7.2, y_z2_start + 13.0, 4.5),
        (a_cx + 6.4, y_z2_end, 2.5),
        (a_cx - 6.4, y_z2_end, 2.5),
        (a_cx - 7.2, y_z2_start + 13.0, 4.5),
    ]
    awl_handle_slot = rounded_rect_path(
        a_cx - 1.4, y_z2_start + 10.0, 2.8, 21.0, r=1.0, ccw=True
    )
    zone2_paths.append(
        "  "
        + path_element(
            f"{polygon_path(awl_handle_pts)} {awl_handle_slot}",
            fill,
            elem_id="moko_z2_awl",
        )
    )

    # 4) Thick Workshop Marker (x_c = bx(0.525) ~ 70.6 mm)
    m_cx = bx(0.525)
    mw = 13.0
    m_top = 13.5
    m_collar = 35.5
    cap_pts = [
        (m_cx - mw / 2.0 + 1.5, m_top, 1.8),
        (m_cx + mw / 2.0 - 1.5, m_top, 1.8),
        (m_cx + mw / 2.0, m_top + 3.5, 0.8),
        (m_cx + mw / 2.0 + 3.4, m_top + 4.8, 0.8),
        (m_cx + mw / 2.0 + 3.4, m_collar + 8.5, 1.0),
        (m_cx + mw / 2.0 + 1.2, m_collar + 8.5, 0.6),
        (m_cx + mw / 2.0 + 1.2, m_top + 8.0, 0.6),
        (m_cx + mw / 2.0, m_top + 8.0, 0.5),
        (m_cx + mw / 2.0, m_collar - 1.2, 0.6),
        (m_cx - mw / 2.0, m_collar - 1.2, 0.6),
        (m_cx - mw / 2.0, m_top + 3.5, 0.8),
    ]
    marker_upper_barrel = rounded_rect_path(
        m_cx - mw / 2.0 - 0.5, m_collar + 1.4, mw + 0.4, y_z1_end - (m_collar + 1.4), r=0.8
    )
    zone1_paths.append(
        "  "
        + path_element(
            f"{polygon_path(cap_pts)} {marker_upper_barrel}",
            fill,
            elem_id="moko_z1_marker",
        )
    )
    marker_lower_barrel = rounded_rect_path(
        m_cx - mw / 2.0 - 0.5, y_z2_start, mw + 0.4, y_z2_end - y_z2_start, r=0.8
    )
    zone2_paths.append(
        "  " + path_element(marker_lower_barrel, fill, elem_id="moko_z2_marker")
    )

    # 5) Graduated Steel Ruler (x_c = bx(0.715) ~ 94.4 mm, width = 16.5 mm)
    r_cx = bx(0.715)
    rw = 16.5
    r_top = 3.0

    def _ruler_segment(y0: float, y1: float, tick_ys: list[float], with_hole: bool) -> str:
        pts: list[tuple[float, float, float]] = [
            (r_cx - rw / 2.0, y0, 1.5 if with_hole else 0.7),
            (r_cx + rw / 2.0, y0, 1.5 if with_hole else 0.7),
            (r_cx + rw / 2.0, y1, 0.7),
            (r_cx - rw / 2.0, y1, 0.7),
        ]
        for idx_t, ty in enumerate(sorted(tick_ys, reverse=True)):
            depth = 6.8 if idx_t % 2 == 0 else 4.4
            pts.extend(
                [
                    (r_cx - rw / 2.0, ty + 1.2, 0.25),
                    (r_cx - rw / 2.0 + depth, ty + 1.2, 0.4),
                    (r_cx - rw / 2.0 + depth, ty - 1.2, 0.4),
                    (r_cx - rw / 2.0, ty - 1.2, 0.25),
                ]
            )
        seg = polygon_path(pts, default_radius=0.4)
        if with_hole:
            hole = circle_path(r_cx + 1.5, y0 + 5.5, 2.2, ccw=True)
            return f"{seg} {hole}"
        return seg

    zone1_paths.append(
        "  "
        + path_element(
            _ruler_segment(r_top, y_z1_end, [15.5, 22.5, 29.5, 36.5, 43.5], with_hole=True),
            fill,
            elem_id="moko_z1_ruler",
        )
    )
    zone2_paths.append(
        "  "
        + path_element(
            _ruler_segment(y_z2_start, y_z2_end, [57.5, 64.5, 71.5, 78.5, 85.5], with_hole=False),
            fill,
            elem_id="moko_z2_ruler",
        )
    )

    # 6) Mini Machinist Try-Square (x_c = bx(0.885) ~ 115.6 mm)
    sq_x = bx(0.885)
    sq_top = 15.0
    sq_upper_pts = [
        (sq_x - 8.5, sq_top, 1.4),
        (sq_x + 11.0, sq_top, 1.4),
        (sq_x + 11.0, sq_top + 9.2, 1.4),
        (sq_x + 1.0, sq_top + 9.2, 1.0),
        (sq_x + 1.0, y_z1_end, 0.5),
        (sq_x - 8.5, y_z1_end, 0.5),
    ]
    sq_hole = circle_path(sq_x - 3.8, sq_top + 4.6, 2.0, ccw=True)
    zone1_paths.append(
        "  "
        + path_element(
            f"{polygon_path(sq_upper_pts)} {sq_hole}",
            fill,
            elem_id="moko_z1_square",
        )
    )
    sq_lower = rounded_rect_path(
        sq_x - 8.5, y_z2_start, 9.5, y_z2_end - y_z2_start, r=0.8
    )
    zone2_paths.append(
        "  " + path_element(sq_lower, fill, elem_id="moko_z2_square")
    )

    # =========================================================================
    # ZONE 3 (y = 102.5..162.5 mm): Front 7.5 cm Pocket Plate (1/4 + 3/4 Split)
    # =========================================================================
    z3_x0 = side_ext + 4.5          # 9.5 mm
    z3_x1 = side_ext + box_w - 4.5  # 125.5 mm (116.0 mm wide inside 125 mm pocket)
    z3_h = min(60.0, front_h - 15.0)
    z3_y0 = protrusion + upper_h + (front_h - z3_h) / 2.0  # 102.5 mm
    z3_y1 = z3_y0 + z3_h  # 162.5 mm
    bt = 3.0  # crisp industrial line weight >= 2.2 mm
    arm_x = 12.0
    arm_y = 11.0

    # 4 outer corner brackets + vertical divider bar right at x = div_x (1/4 split!)
    tl_br = polygon_path(
        [
            (z3_x0, z3_y0, 1.4),
            (z3_x0 + arm_x, z3_y0, 0.7),
            (z3_x0 + arm_x, z3_y0 + bt, 0.7),
            (z3_x0 + bt, z3_y0 + bt, 0.5),
            (z3_x0 + bt, z3_y0 + arm_y, 0.7),
            (z3_x0, z3_y0 + arm_y, 0.7),
        ]
    )
    tr_br = polygon_path(
        [
            (z3_x1 - arm_x, z3_y0, 0.7),
            (z3_x1, z3_y0, 1.4),
            (z3_x1, z3_y0 + arm_y, 0.7),
            (z3_x1 - bt, z3_y0 + arm_y, 0.7),
            (z3_x1 - bt, z3_y0 + bt, 0.5),
            (z3_x1 - arm_x, z3_y0 + bt, 0.7),
        ]
    )
    bl_br = polygon_path(
        [
            (z3_x0, z3_y1 - arm_y, 0.7),
            (z3_x0 + bt, z3_y1 - arm_y, 0.7),
            (z3_x0 + bt, z3_y1 - bt, 0.5),
            (z3_x0 + arm_x, z3_y1 - bt, 0.7),
            (z3_x0 + arm_x, z3_y1, 0.7),
            (z3_x0, z3_y1, 1.4),
        ]
    )
    br_br = polygon_path(
        [
            (z3_x1 - bt, z3_y1 - arm_y, 0.7),
            (z3_x1, z3_y1 - arm_y, 0.7),
            (z3_x1, z3_y1, 1.4),
            (z3_x1 - arm_x, z3_y1, 0.7),
            (z3_x1 - arm_x, z3_y1 - bt, 0.7),
            (z3_x1 - bt, z3_y1 - bt, 0.5),
        ]
    )
    # Full-height vertical divider bar reflecting the real 1/4 interior separator
    div_bar = rounded_rect_path(div_x - bt / 2.0, z3_y0, bt, z3_h, r=1.1)
    # Subtle top & bottom horizontal accent rails inside the wider 3/4 right cell
    r_rail_x0 = div_x + 9.0
    r_rail_w = max(20.0, (z3_x1 - arm_x - 6.0) - r_rail_x0)
    top_r_rail = rounded_rect_path(r_rail_x0, z3_y0, r_rail_w, bt, r=1.0)
    bot_r_rail = rounded_rect_path(r_rail_x0, z3_y1 - bt, r_rail_w, bt, r=1.0)

    zone3_paths = [
        "  "
        + path_element(
            f"{tl_br} {tr_br} {bl_br} {br_br} {div_bar} {top_r_rail} {bot_r_rail}",
            fill,
            elem_id="moko_z3_divided_frame",
        )
    ]

    # White labels on Zone 3:
    # 1) Left 1/4 cell (x = z3_x0+bt .. div_x-bt/2): "LÁPICES" vertical (-90 deg)
    left_cx = (z3_x0 + bt + div_x - bt / 2.0) / 2.0
    z3_cy = (z3_y0 + z3_y1) / 2.0
    left_cap_h = 13.0
    left_fs = cap_height_to_font_size(left_cap_h)
    left_bo, _, _ = _baseline_for_centered_cap(left_label, left_fs, 0.0, letter_spacing=0.6)
    label_elems = [
        "  "
        + text_element(
            0.0,
            left_bo,
            left_label,
            left_fs,
            label_fill,
            anchor="middle",
            letter_spacing=0.6,
            transform=f"translate({fmt(left_cx)}, {fmt(z3_cy)}) rotate(-90)",
            elem_id="moko_z3_label_left",
        )
    ]

    # 2) Right 3/4 cell (x = div_x+bt/2 .. z3_x1-bt): "PEQUEÑAS" / "HERRAMIENTAS" (2 lines)
    right_cx = (div_x + bt / 2.0 + z3_x1 - bt) / 2.0
    right_cap_h = 13.0
    right_fs = cap_height_to_font_size(right_cap_h)
    line1 = str(right_lines[0]) if len(right_lines) >= 1 else "PEQUEÑAS"
    line2 = str(right_lines[1]) if len(right_lines) >= 2 else "HERRAMIENTAS"
    b1, _, _ = _baseline_for_centered_cap(line1, right_fs, z3_cy - 10.5, letter_spacing=0.4)
    b2, _, _ = _baseline_for_centered_cap(line2, right_fs, z3_cy + 10.5, letter_spacing=-0.2)
    label_elems.extend(
        [
            "  "
            + text_element(
                right_cx,
                b1,
                line1,
                right_fs,
                label_fill,
                anchor="middle",
                letter_spacing=0.4,
                elem_id="moko_z3_label_right_1",
            ),
            "  "
            + text_element(
                right_cx,
                b2,
                line2,
                right_fs,
                label_fill,
                anchor="middle",
                letter_spacing=-0.2,
                elem_id="moko_z3_label_right_2",
            ),
        ]
    )

    body = [
        '  <g id="layer_moko_zone1_topper">',
        *zone1_paths,
        "  </g>",
        '  <g id="layer_moko_zone2_backplate">',
        *zone2_paths,
        "  </g>",
        '  <g id="layer_moko_zone3_front">',
        *zone3_paths,
        "  </g>",
        '  <g id="layer_labels">',
        *label_elems,
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 06 — Adjustable Wrench (Llave Inglesa)
# ---------------------------------------------------------------------------


@register_silhouette("06_llave_inglesa")
def build_06_adjustable_wrench(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build realistic 200 mm vertical adjustable wrench with open jaws and hang hole."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    sx = w / 66.0
    sy = h / 215.0

    # Scaled industrial adjustable wrench (200 x 58 mm realistic proportions)
    raw_outer: list[tuple[float, float, float]] = [
        (37.0, 2.0, 3.0),
        (55.0, 11.0, 8.0),
        (63.0, 34.0, 12.0),
        (56.0, 62.0, 10.0),
        (43.5, 76.0, 8.0),
        (45.5, 198.0, 11.0),
        (33.0, 213.0, 11.0),
        (20.5, 198.0, 11.0),
        (22.5, 76.0, 8.0),
        (11.0, 65.0, 6.0),
        (4.0, 44.0, 7.0),
        (6.0, 24.0, 4.0),
        (16.0, 13.0, 2.5),
        (20.0, 14.5, 1.5),
        (16.0, 38.0, 2.5),
        (29.0, 40.5, 2.5),
        (34.5, 4.0, 2.0),
    ]
    outer_pts = [(x * sx, y * sy, r * min(sx, sy)) for x, y, r in raw_outer]
    outer_d = polygon_path(outer_pts, default_radius=2.2)

    worm_win = rounded_rect_path(
        25.0 * sx, 48.0 * sy, 18.0 * sx, 15.0 * sy, r=2.2, ccw=True
    )
    gear_ribs = " ".join(
        [
            rounded_rect_path(27.8 * sx, 50.6 * sy, 2.6 * sx, 9.8 * sy, r=0.7),
            rounded_rect_path(32.7 * sx, 50.6 * sy, 2.6 * sx, 9.8 * sy, r=0.7),
            rounded_rect_path(37.6 * sx, 50.6 * sy, 2.6 * sx, 9.8 * sy, r=0.7),
        ]
    )
    shaft_slot = capsule_path(
        29.2 * sx, 92.0 * sy, 7.6 * sx, 82.0 * sy, ccw=True
    )
    hang_hole = circle_path(33.0 * sx, 197.0 * sy, 5.2, ccw=True)

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{outer_d} {worm_win} {shaft_slot} {hang_hole}",
            fill,
            elem_id="wrench_body",
        ),
        "  " + path_element(gear_ribs, fill, elem_id="wrench_worm_gear"),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 07 — Combination Pliers (180 mm, real scale)
# ---------------------------------------------------------------------------


@register_silhouette("07_alicates_universales")
def build_07_combination_pliers(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build realistic 180 mm vertical Knipex-style combination pliers."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    cx = w / 2.0
    sx = w / 70.0
    sy = h / 190.0

    def pt(dx: float, y: float, r: float) -> tuple[float, float, float]:
        return (cx + dx * sx, y * sy, r * min(sx, sy))

    head_pts = [
        pt(1.5, 2.0, 1.5),
        pt(8.5, 3.0, 2.5),
        pt(13.5, 36.0, 5.0),
        pt(18.0, 56.0, 8.0),
        pt(15.0, 77.0, 6.0),
        pt(6.5, 81.0, 2.5),
        pt(1.8, 72.0, 1.5),
        pt(-1.8, 72.0, 1.5),
        pt(-6.5, 81.0, 2.5),
        pt(-15.0, 77.0, 6.0),
        pt(-18.0, 56.0, 8.0),
        pt(-13.5, 36.0, 5.0),
        pt(-8.5, 3.0, 2.5),
        pt(-1.5, 2.0, 1.5),
        pt(-1.5, 19.0, 1.0),
        pt(-5.2, 24.5, 3.0),
        pt(-5.2, 37.5, 3.0),
        pt(-1.6, 42.5, 1.0),
        pt(-1.6, 49.0, 1.0),
        pt(1.6, 49.0, 1.0),
        pt(1.6, 42.5, 1.0),
        pt(5.2, 37.5, 3.0),
        pt(5.2, 24.5, 3.0),
        pt(1.5, 19.0, 1.0),
    ]
    head_d = polygon_path(head_pts, default_radius=1.8)
    rivet_hole = circle_path(cx, 62.5 * sy, 3.6, ccw=True)

    left_handle = polygon_path(
        [
            pt(-16.5, 83.5, 3.0),
            pt(-6.0, 84.5, 2.5),
            pt(-9.5, 128.0, 12.0),
            pt(-11.5, 184.0, 5.5),
            pt(-21.5, 188.0, 6.0),
            pt(-26.0, 178.0, 6.0),
            pt(-25.0, 124.0, 14.0),
            pt(-23.0, 96.0, 4.0),
            pt(-32.0, 92.0, 3.0),
            pt(-31.0, 85.0, 3.0),
        ],
        default_radius=2.5,
    )
    right_handle = polygon_path(
        [
            pt(6.0, 84.5, 2.5),
            pt(16.5, 83.5, 3.0),
            pt(31.0, 85.0, 3.0),
            pt(32.0, 92.0, 3.0),
            pt(23.0, 96.0, 4.0),
            pt(25.0, 124.0, 14.0),
            pt(26.0, 178.0, 6.0),
            pt(21.5, 188.0, 6.0),
            pt(11.5, 184.0, 5.5),
            pt(9.5, 128.0, 12.0),
        ],
        default_radius=2.5,
    )

    body = [
        '  <g id="layer_silhouette">',
        "  " + path_element(f"{head_d} {rivet_hole}", fill, elem_id="pliers_head"),
        "  "
        + path_element(
            f"{left_handle} {right_handle}", fill, elem_id="pliers_handles"
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 08 — Electrician's Scissors (Bellota 26010, 140 mm, upside-down & closed)
# ---------------------------------------------------------------------------


@register_silhouette("08_tijeras_electricista")
def build_08_electrician_scissors(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build slim 140 mm Bellota 26010 electrician's scissors hanging upside-down & closed."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    cx = w / 2.0  # 28.0

    # Handles on TOP (hanging securely from hooks), closed slim blades pointing DOWN
    outer_pts: list[tuple[float, float, float]] = [
        # Top center slit between the two closed slim loops
        (cx + 1.8, 18.0, 3.0),
        # Right slim handle ring outer sweep (Bellota 26010 proportions, max half-w ~26 mm)
        (cx + 12.0, 2.0, 10.0),
        (cx + 25.5, 14.0, 11.0),
        (cx + 26.5, 42.0, 12.0),
        (cx + 19.0, 64.0, 7.0),
        # Narrow shoulder into pivot joint
        (cx + 9.2, 74.0, 4.0),
        (cx + 9.6, 86.0, 3.0),
        # Signature Bellota 26010 wire-stripping semicircular notch on right blade edge
        (cx + 8.6, 92.5, 1.0),
        (cx + 4.4, 95.5, 2.0),
        (cx + 4.4, 99.5, 2.0),
        (cx + 8.2, 102.5, 1.0),
        # Slim closed blades tapering cleanly to a fine rounded tip at y=138
        (cx + 6.4, 120.0, 3.0),
        (cx + 2.2, 138.0, 2.0),
        (cx - 2.2, 138.0, 2.0),
        (cx - 6.8, 120.0, 3.0),
        # Left straight closed blade edge rising smoothly to pivot
        (cx - 9.2, 86.0, 3.0),
        (cx - 9.2, 74.0, 4.0),
        # Left slim handle ring outer sweep
        (cx - 19.0, 64.0, 7.0),
        (cx - 26.5, 42.0, 12.0),
        (cx - 25.5, 14.0, 11.0),
        (cx - 12.0, 2.0, 10.0),
        (cx - 1.8, 18.0, 3.0),
        # Clean vertical inner slit separating the two closed handle rings down to pivot neck
        (cx - 1.8, 63.0, 2.0),
        (cx, 69.0, 1.6),
        (cx + 1.8, 63.0, 2.0),
    ]
    outer_d = polygon_path(outer_pts, default_radius=2.2)

    # Central pivot screw hole (evenodd)
    pivot_hole = circle_path(cx, 79.0, 2.5, ccw=True)

    # Two slim elongated finger-ring openings (13 x 40 mm, easy weeding)
    left_ring_hole = ellipse_path(cx - 13.6, 35.0, 6.4, 21.0, ccw=True)
    right_ring_hole = ellipse_path(cx + 13.6, 35.0, 6.4, 21.0, ccw=True)

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{outer_d} {pivot_hole} {left_ring_hole} {right_ring_hole}",
            fill,
            elem_id="scissors_body",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 09 — Large 18 mm Utility Knife (HORIZONTAL, clean silhouette, 136 x 34 mm)
# ---------------------------------------------------------------------------


@register_silhouette("09_cuter_grande")
def build_09_large_cutter(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build horizontal ergonomic 18 mm snap-off utility knife (no numeric label)."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    cy = h / 2.0  # 17.0

    # Horizontal ergonomic grip body (x = 1..100, height ~32 mm)
    body_pts: list[tuple[float, float, float]] = [
        (1.0, cy - 11.2, 5.0),
        (27.0, cy - 15.6, 8.0),
        (59.0, cy - 13.2, 8.0),
        (83.0, cy - 15.2, 6.0),
        (100.0, cy - 9.8, 2.5),
        (100.0, cy + 9.8, 2.5),
        (83.0, cy + 15.2, 6.0),
        (59.0, cy + 13.2, 8.0),
        (27.0, cy + 15.6, 8.0),
        (1.0, cy + 11.2, 5.0),
    ]
    body_d = polygon_path(body_pts, default_radius=2.5)

    # Recessed horizontal slider track cutout + floating thumb slider button
    track_cutout = capsule_path(29.0, cy - 5.2, 52.0, 10.4, ccw=True)
    slider_btn = rounded_rect_path(55.0, cy - 2.8, 15.0, 5.6, r=1.8)
    # Rear hang hole
    hang_hole = circle_path(12.0, cy, 3.0, ccw=True)

    # 3 horizontal snap-off 18 mm blade segments protruding right (x = 103..135)
    by0, by1 = cy - 9.0, cy + 9.0
    seg1 = polygon_path(
        [(103.0, by0, 0.4), (113.5, by0, 0.4), (103.0, by1, 0.4)]
    )
    seg2 = polygon_path(
        [(116.5, by0, 0.4), (124.5, by0, 0.4), (114.0, by1, 0.4), (106.0, by1, 0.4)]
    )
    seg3 = polygon_path(
        [(127.5, by0, 0.4), (135.5, by0, 0.5), (125.0, by1, 0.4), (117.0, by1, 0.4)]
    )

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{body_d} {track_cutout} {hang_hole}",
            fill,
            elem_id="cutter_18_body",
        ),
        "  " + path_element(slider_btn, fill, elem_id="cutter_18_slider"),
        "  "
        + path_element(
            f"{seg1} {seg2} {seg3}", fill, elem_id="cutter_18_blade"
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 10 — Small 9 mm Precision Cutter (HORIZONTAL, clean silhouette, 104 x 20 mm)
# ---------------------------------------------------------------------------


@register_silhouette("10_cuter_pequeno")
def build_10_small_cutter(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build horizontal slim 9 mm precision metal cutter (no numeric label)."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    cy = h / 2.0  # 10.0

    # Detached slotted snap-off rear end-cap (x = 1..11)
    end_cap = rounded_rect_path(1.0, cy - 7.5, 10.0, 15.0, r=2.5)
    cap_slot = rect_path(4.6, cy - 3.8, 2.8, 7.6, ccw=True)

    # Slim straight metallic barrel (x = 13.5..77, height 16 mm)
    barrel_pts = [
        (13.5, cy - 8.0, 1.5),
        (70.5, cy - 8.0, 1.8),
        (77.0, cy - 5.5, 1.5),
        (77.0, cy + 5.5, 1.5),
        (70.5, cy + 8.0, 1.8),
        (13.5, cy + 8.0, 1.5),
    ]
    barrel_d = polygon_path(barrel_pts, default_radius=1.4)
    slider_slot = capsule_path(25.5, cy - 2.2, 34.0, 4.4, ccw=True)

    # Acute 30-degree 9 mm snap-off blade protruding right (x = 79.5..103.5)
    by0, by1 = cy - 4.5, cy + 4.5
    seg1 = polygon_path(
        [(79.5, by0, 0.4), (91.5, by0, 0.4), (82.0, by1, 0.4), (79.5, by1, 0.4)]
    )
    seg2 = polygon_path(
        [(94.5, by0, 0.4), (103.5, by0, 0.5), (91.5, by1, 0.4), (85.0, by1, 0.4)]
    )

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{end_cap} {cap_slot}", fill, elem_id="cutter_9_endcap"
        ),
        "  "
        + path_element(
            f"{barrel_d} {slider_slot}", fill, elem_id="cutter_9_barrel"
        ),
        "  " + path_element(f"{seg1} {seg2}", fill, elem_id="cutter_9_blade"),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 11 — 5M Tape Measure (real scale 82 x 78 mm)
# ---------------------------------------------------------------------------


@register_silhouette("11_flexometro")
def build_11_tape_measure(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build realistic 5M workshop tape measure with thumb brake, hook, and '5M' badge."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    sx = w / 96.0
    sy = h / 92.0
    label = str(item.get("label_text", "5M"))

    raw_casing: list[tuple[float, float, float]] = [
        (30.0, 12.0, 8.0),
        (66.0, 10.0, 14.0),
        (88.0, 24.0, 14.0),
        (94.0, 56.0, 14.0),
        (86.0, 86.0, 10.0),
        (22.0, 86.0, 6.0),
        (17.0, 74.0, 4.0),
        (17.0, 44.0, 5.0),
    ]
    casing_pts = [(x * sx, y * sy, r * min(sx, sy)) for x, y, r in raw_casing]
    casing_d = polygon_path(casing_pts, default_radius=5.0)

    win_x, win_y = 31.0 * sx, 32.0 * sy
    win_w, win_h = 48.0 * sx, 36.0 * sy
    nameplate_hole = rounded_rect_path(win_x, win_y, win_w, win_h, r=5.5, ccw=True)

    raw_brake = [
        (16.0, 20.0, 2.0),
        (23.5, 24.5, 1.5),
        (14.5, 43.0, 1.5),
        (7.5, 38.5, 2.5),
    ]
    brake_d = polygon_path(
        [(x * sx, y * sy, r * min(sx, sy)) for x, y, r in raw_brake],
        default_radius=1.2,
    )

    raw_hook = [
        (1.0, 69.0, 1.5),
        (6.2, 69.0, 1.2),
        (6.2, 76.5, 0.8),
        (14.4, 76.5, 0.8),
        (14.4, 84.5, 0.8),
        (6.2, 84.5, 0.8),
        (6.2, 89.5, 1.2),
        (1.0, 89.5, 1.5),
    ]
    hook_d = polygon_path(
        [(x * sx, y * sy, r * min(sx, sy)) for x, y, r in raw_hook],
        default_radius=0.8,
    )
    clip_tab = rounded_rect_path(44.0 * sx, 2.0 * sy, 26.0 * sx, 5.2 * sy, r=2.0)

    label_fill = _label_hex(cfg, item)
    cap_h = 16.5
    font_size = cap_height_to_font_size(cap_h)
    baseline_y, _, _ = _baseline_for_centered_cap(
        label, font_size, win_y + win_h / 2.0, letter_spacing=1.2
    )

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{casing_d} {nameplate_hole}", fill, elem_id="tape_measure_casing"
        ),
        "  "
        + path_element(
            f"{brake_d} {hook_d} {clip_tab}", fill, elem_id="tape_measure_details"
        ),
        "  </g>",
        '  <g id="layer_labels">',
        "  "
        + text_element(
            win_x + win_w / 2.0,
            baseline_y,
            label,
            font_size,
            label_fill,
            anchor="middle",
            letter_spacing=1.2,
            elem_id="tape_measure_label",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 12 — Modular Drill Bit Category Labels (3 independent blocks)
# ---------------------------------------------------------------------------


@register_silhouette("12_etiquetas_brocas")
def build_12_drill_bit_labels(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build 3 independent tricolor drill-bit labels (METAL · MADERA · HORMIGÓN)."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    raw_specs = item.get("category_specs")
    if raw_specs:
        specs = list(raw_specs)
    else:
        cats = list(item.get("categories", ["METAL", "MADERA", "HORMIGÓN"]))
        specs = [{"label": c, "color_key": item["color_key"]} for c in cats]
    n = len(specs)

    gap = 10.0 if w <= 255.0 else 15.0
    block_w = (w - (n - 1) * gap) / n
    cap_h = 14.8 if w <= 255.0 else 16.2
    font_size = cap_height_to_font_size(cap_h)

    bracket_paths: list[str] = []
    label_elems: list[str] = []

    for i, spec in enumerate(specs):
        cat = str(spec["label"])
        cat_fill = _palette_hex(cfg, str(spec["color_key"]))
        x0 = i * (block_w + gap)
        cx = x0 + block_w / 2.0
        ls = 1.4
        _, tw, _ = _baseline_for_centered_cap(cat, font_size, 11.2, letter_spacing=ls)
        if tw > block_w - 8.0:
            ls = 0.6
        baseline_y, _, _ = _baseline_for_centered_cap(
            cat, font_size, 10.8, letter_spacing=ls
        )
        label_elems.append(
            "  "
            + text_element(
                cx,
                baseline_y,
                cat,
                font_size,
                cat_fill,
                anchor="middle",
                letter_spacing=ls,
                elem_id=f"drill_label_{i + 1}",
            )
        )

        # Individual industrial underline bracket per category in matching vinyl color
        bar_pts = [
            (x0, h - 6.5, 0.8),
            (x0 + 3.2, h - 6.5, 0.6),
            (x0 + 3.2, h - 3.4, 0.5),
            (x0 + block_w - 3.2, h - 3.4, 0.5),
            (x0 + block_w - 3.2, h - 6.5, 0.6),
            (x0 + block_w, h - 6.5, 0.8),
            (x0 + block_w, h, 1.2),
            (x0, h, 1.2),
        ]
        bracket_paths.append(
            "  "
            + path_element(
                polygon_path(bar_pts), cat_fill, elem_id=f"drill_bracket_{i + 1}"
            )
        )

    body = [
        '  <g id="layer_silhouette">',
        *bracket_paths,
        "  </g>",
        '  <g id="layer_labels">',
        *label_elems,
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 13 — Caulking Gun (Vertical Hanging, Layered Red "SILICONA" on Yellow Cartridge)
# ---------------------------------------------------------------------------


@register_silhouette("13_pistola_silicona")
def build_13_caulking_gun(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build vertical hanging skeleton caulking gun with red 'SILICONA' layered on cartridge.

    Cradle and nozzle centerline stays strictly at `x_local = 86.0 mm` (aligned
    with Panel 1 stabilizer magnet `cx_mm = 282.0`).
    """
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    label = str(item.get("label_text", "SILICONA"))
    label_fill = _label_hex(cfg, item)

    # Outer vertical skeleton frame centered on x = 86.0 mm (rails x=60..68.5 and 103.5..112)
    gun_pts: list[tuple[float, float, float]] = [
        # Top J-hook hanging loop
        (64.0, 12.0, 3.0),
        (70.0, 2.0, 4.0),
        (82.0, 2.0, 4.0),
        (90.0, 10.0, 4.0),
        # Vertical pusher rod descending into cradle top plate (centered on x=86)
        (90.0, 56.0, 2.0),
        # Cradle upper plate extending right to x=112
        (112.0, 58.0, 4.0),
        # Right outer cradle rail descending to front plate
        (112.0, 196.0, 4.0),
        # Front cradle plate going left to x=60
        (60.0, 196.0, 4.0),
        # Left cradle rail rising up to trigger pivot
        (60.0, 114.0, 2.5),
        # Curved trigger lever extending left
        (42.0, 112.0, 5.0),
        (14.0, 100.0, 4.5),
        (18.0, 90.0, 4.0),
        (44.0, 100.0, 4.5),
        (58.0, 96.0, 2.5),
        # Bridge between trigger and main pistol grip
        (58.0, 84.0, 2.5),
        # Main pistol grip extending left
        (32.0, 80.0, 5.0),
        (4.0, 72.0, 6.0),
        (4.0, 52.0, 7.0),
        (54.0, 60.0, 5.0),
        # Up left side of pusher rod back to J-hook
        (80.0, 56.0, 2.5),
        (80.0, 13.0, 2.0),
        (77.0, 11.0, 1.5),
        (71.0, 17.0, 2.5),
    ]
    gun_d = polygon_path(gun_pts, default_radius=2.2)

    # Widened open vertical skeleton cradle window (x=68.5..103.5, width 35.0 mm, center 86.0)
    cradle_win = rounded_rect_path(68.5, 68.0, 35.0, 118.0, r=3.2, ccw=True)
    # Solid yellow cartridge floating inside window (x=73.5..98.5, width 25.0 mm, y=73.5..180.5)
    cartridge = rounded_rect_path(73.5, 73.5, 25.0, 107.0, r=2.8)

    # Tapered conical plastic nozzle pointing DOWN, centered on x=86.0 (3.5 mm gap below cradle)
    nozzle_pts = [
        (74.0, 200.0, 1.5),
        (98.0, 200.0, 1.5),
        (94.5, 206.5, 1.0),
        (89.5, 248.0, 1.0),
        (82.5, 245.5, 1.0),
        (77.5, 206.5, 1.0),
    ]
    nozzle_d = polygon_path(nozzle_pts, default_radius=1.2)

    # Red "SILICONA" (cap_h = 14.5 mm, rotated -90 deg) centered DIRECTLY ON the yellow cartridge
    cap_h = 14.5
    font_size = cap_height_to_font_size(cap_h)
    lbl_cx = 86.0
    lbl_cy = 127.0
    baseline_offset, _, _ = _baseline_for_centered_cap(
        label, font_size, 0.0, letter_spacing=1.5
    )

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{gun_d} {cradle_win}", fill, elem_id="caulking_gun_frame"
        ),
        "  "
        + path_element(
            f"{cartridge} {nozzle_d}",
            fill,
            elem_id="caulking_gun_cartridge_nozzle",
        ),
        "  </g>",
        '  <g id="layer_labels">',
        "  "
        + text_element(
            0.0,
            baseline_offset,
            label,
            font_size,
            label_fill,
            anchor="middle",
            letter_spacing=1.5,
            transform=f"translate({fmt(lbl_cx)}, {fmt(lbl_cy)}) rotate(-90)",
            elem_id="caulking_gun_label",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 14 — Progressive Set of 6 Independent Double Open-End Wrenches
# ---------------------------------------------------------------------------


def _build_double_open_wrench_path(
    cx: float,
    cy_mid: float,
    length_mm: float,
    top_head_w: float,
    bot_head_w: float,
    shaft_w: float,
    top_jaw_gap: float,
    bot_jaw_gap: float,
) -> str:
    """Build an authentic DIN 3110 double open-end spanner (smaller jaw top, larger bottom)."""
    half_l = length_mm / 2.0
    half_sw = shaft_w / 2.0

    # Top head (smaller caliber, e.g. 6 in 6-7)
    thw = top_head_w / 2.0
    t_jaw_depth = top_head_w * 0.62
    t_head_h = top_head_w * 0.96
    t_tilt_x = top_head_w * 0.14
    y_top = -half_l
    y_top_neck = y_top + t_head_h

    t_right_tip = (t_tilt_x + thw * 0.72, y_top + t_head_h * 0.02, 2.0)
    t_right_cheek = (thw, y_top + t_head_h * 0.48, top_head_w * 0.28)
    t_left_tip = (t_tilt_x - thw * 0.78, y_top + t_head_h * 0.22, 1.8)
    t_left_throat = (-top_jaw_gap * 0.52, y_top + t_jaw_depth, 2.0)
    t_right_throat = (top_jaw_gap * 0.52, y_top + t_jaw_depth - 1.8, 2.0)
    t_right_inner = (t_tilt_x + top_jaw_gap * 0.36, y_top + t_head_h * 0.04, 1.4)
    t_left_inner = (t_tilt_x - top_jaw_gap * 0.62, y_top + t_head_h * 0.24, 1.4)

    # Bottom head (larger caliber, e.g. 7 in 6-7, rotated 180 deg)
    bhw = bot_head_w / 2.0
    b_jaw_depth = bot_head_w * 0.62
    b_head_h = bot_head_w * 0.96
    b_tilt_x = bot_head_w * 0.14
    y_bot = half_l
    y_bot_neck = y_bot - b_head_h

    b_left_tip = (-(b_tilt_x + bhw * 0.72), y_bot - b_head_h * 0.02, 2.2)
    b_left_cheek = (-bhw, y_bot - b_head_h * 0.48, bot_head_w * 0.28)
    b_right_tip = (-(b_tilt_x - bhw * 0.78), y_bot - b_head_h * 0.22, 2.0)
    b_right_throat = (bot_jaw_gap * 0.52, y_bot - b_jaw_depth, 2.2)
    b_left_throat = (-bot_jaw_gap * 0.52, y_bot - b_jaw_depth + 1.8, 2.2)
    b_left_inner = (-(b_tilt_x + bot_jaw_gap * 0.36), y_bot - b_head_h * 0.04, 1.5)
    b_right_inner = (-(b_tilt_x - bot_jaw_gap * 0.62), y_bot - b_head_h * 0.24, 1.5)

    local_pts: list[tuple[float, float, float]] = [
        t_right_inner,
        t_right_tip,
        t_right_cheek,
        (half_sw, y_top_neck + 4.5, 4.2),
        (half_sw, y_bot_neck - 4.5, 4.2),
        (bhw * 0.96, y_bot - b_head_h * 0.54, bot_head_w * 0.26),
        b_right_tip,
        b_right_inner,
        b_right_throat,
        b_left_throat,
        b_left_inner,
        b_left_tip,
        b_left_cheek,
        (-half_sw, y_bot_neck - 4.5, 4.2),
        (-half_sw, y_top_neck + 4.5, 4.2),
        (-thw * 0.96, y_top + t_head_h * 0.54, top_head_w * 0.26),
        t_left_tip,
        t_left_inner,
        t_left_throat,
        t_right_throat,
    ]

    placed = [(cx + px, cy_mid + py, pr) for px, py, pr in local_pts]
    return polygon_path(placed, default_radius=1.8)


@register_silhouette("14_juego_llaves_fijas")
def build_14_open_end_wrenches(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build 5 compact progressive double open-end spanners (6-7 to 14-15)."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    sizes = [str(s) for s in item.get("sizes_mm", ["6-7", "8-9", "10-11", "12-13", "14-15"])]
    n = len(sizes)

    # Compact real DIN 3110 double spanner proportions sized for 245 mm active magnetic track
    lengths = [118.0 + (184.0 - 118.0) * (i / max(1, n - 1)) for i in range(n)]
    top_hws = [17.2 + (29.2 - 17.2) * (i / max(1, n - 1)) for i in range(n)]
    bot_hws = [19.2 + (31.6 - 19.2) * (i / max(1, n - 1)) for i in range(n)]
    shaft_ws = [5.8 + (10.2 - 5.8) * (i / max(1, n - 1)) for i in range(n)]
    top_gaps = [5.8 + (11.4 - 5.8) * (i / max(1, n - 1)) for i in range(n)]
    bot_gaps = [6.6 + (12.8 - 6.6) * (i / max(1, n - 1)) for i in range(n)]

    # Allocate slightly wider slots for 5-character labels ("10-11", "12-13", "14-15")
    # so adjacent white calibers maintain crisp >= 7 mm separation inside w = 172 mm
    col_ws = [
        max(bhw, 30.5 if len(sz) >= 5 else 22.0)
        for bhw, sz in zip(bot_hws, sizes)
    ]
    total_cols = sum(col_ws)
    gap = (w - total_cols) / max(1, n - 1)

    label_fill = _label_hex(cfg, item)
    cap_h = 13.0
    font_size = cap_height_to_font_size(cap_h)
    # Centered vertically around magnetic bar axis on Panel 3 (y_local ~ 120 mm)
    cy_mid = 124.0

    wrench_paths: list[str] = []
    label_elems: list[str] = []

    cursor_x = 0.0
    for i, sz in enumerate(sizes):
        cw = col_ws[i]
        cx = cursor_x + cw / 2.0
        cursor_x += cw + gap

        wrench_d = _build_double_open_wrench_path(
            cx=cx,
            cy_mid=cy_mid,
            length_mm=lengths[i],
            top_head_w=top_hws[i],
            bot_head_w=bot_hws[i],
            shaft_w=shaft_ws[i],
            top_jaw_gap=top_gaps[i],
            bot_jaw_gap=bot_gaps[i],
        )
        wrench_paths.append(
            "  " + path_element(wrench_d, fill, elem_id=f"wrench_{i + 1}")
        )

        ls = -0.35 if len(sz) >= 5 else 0.0
        baseline_y, _, _ = _baseline_for_centered_cap(
            sz, font_size, 10.5, letter_spacing=ls
        )
        label_elems.append(
            "  "
            + text_element(
                cx,
                baseline_y,
                sz,
                font_size,
                label_fill,
                anchor="middle",
                letter_spacing=ls,
                elem_id=f"wrench_label_{i + 1}",
            )
        )

    body = [
        '  <g id="layer_silhouette">',
        *wrench_paths,
        "  </g>",
        '  <g id="layer_labels">',
        *label_elems,
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 15 — Slim Foldable Magnetic Allen Key Case (Amazon Basics 26-pc, 68 x 178 mm)
# ---------------------------------------------------------------------------


@register_silhouette("15_juego_llaves_allen")
def build_15_allen_and_parts(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build slim vertical foldable ball-end Allen key organizer case (68 x 178 mm).

    Fits cleanly right beside the 5 double wrenches on the SAME 30 cm magnetic bar
    (`y_local = 78..118`):
    - Top (`y = 2..18`): Bold "ALLEN" title above the bar.
    - Upper (`y = 24..72`): 5 stepped ball-end L-keys folded compactly in ascending row.
    - Lower (`y = 76..176`): Slim hinged organizer case body with center fold slot and
      lower hex emblem clearly visible below the magnetic bar.
    """
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    cx = w / 2.0
    title_text = str(item.get("title_text", "ALLEN"))

    silhouette_elems: list[str] = []
    label_elems: list[str] = []

    # 1) Bold "ALLEN" header cleanly above the keys & magnetic bar (white matte)
    label_fill = _label_hex(cfg, item)
    title_fs = cap_height_to_font_size(14.8)
    title_by, _, _ = _baseline_for_centered_cap(
        title_text, title_fs, 9.0, letter_spacing=1.5
    )
    label_elems.append(
        "  "
        + text_element(
            cx,
            title_by,
            title_text,
            title_fs,
            label_fill,
            anchor="middle",
            letter_spacing=1.5,
            elem_id="allen_title",
        )
    )

    # 2) 5 stepped ball-end L-keys emerging compactly above the slim foldable case
    #    Scaled cleanly to fit w = 62.0 mm (245 mm active magnetic track alongside 5 spanners)
    sx = w / 68.0
    key_specs = [
        # (x_shaft, y_top, thick, arm_w)
        (7.5 * sx, 52.0, max(2.8, 3.2 * sx), 7.8 * sx),
        (18.0 * sx, 46.5, max(3.3, 3.8 * sx), 8.8 * sx),
        (29.5 * sx, 41.0, max(3.9, 4.4 * sx), 10.0 * sx),
        (42.0 * sx, 35.0, max(4.6, 5.2 * sx), 11.0 * sx),
        (55.5 * sx, 28.5, max(5.2, 6.0 * sx), 10.5 * sx),
    ]
    y_keys_base = 72.0
    for idx_k, (xs, yt, th, aw) in enumerate(key_specs):
        outer_r = min(th * 0.78, 3.0)
        inner_r = min(th * 0.38, 1.5)
        x_arm_end = min(xs + aw, w - 1.5)
        key_pts = [
            (xs, yt, outer_r),
            (x_arm_end, yt, th * 0.45),
            (x_arm_end, yt + th, th * 0.45),
            (xs + th, yt + th, inner_r),
            (xs + th, y_keys_base, 0.7),
            (xs, y_keys_base, 0.7),
        ]
        silhouette_elems.append(
            "  "
            + path_element(
                polygon_path(key_pts, default_radius=0.7),
                fill,
                elem_id=f"allen_case_key_{idx_k + 1}",
            )
        )

    # 3) Slim foldable hinged organizer case body (y = 76..176)
    case_outer = polygon_path(
        [
            (5.0, 82.0, 3.5),
            (w - 5.0, 75.5, 3.5),
            (w - 3.5, 170.0, 6.0),
            (w - 11.0, 176.5, 5.0),
            (11.0, 176.5, 5.0),
            (3.5, 170.0, 6.0),
        ],
        default_radius=3.5,
    )

    # Center vertical fold-hinge slot cutout
    hinge_slot = capsule_path(cx - 2.2, 88.0, 4.4, 32.0, ccw=True)

    # Prominent hex-socket emblem cutout in lower section (y = 132..164, fully visible BELOW bar!)
    hex_outer_cut = polygon_path(
        regular_polygon_points(cx, 148.0, 13.8, sides=6, angle_offset_deg=-90.0),
        default_radius=1.6,
        ccw=True,
    )
    hex_inner_core = polygon_path(
        regular_polygon_points(cx, 148.0, 6.8, sides=6, angle_offset_deg=-90.0),
        default_radius=0.9,
    )

    silhouette_elems.append(
        "  "
        + path_element(
            f"{case_outer} {hinge_slot} {hex_outer_cut}",
            fill,
            elem_id="allen_case_body",
        )
    )
    silhouette_elems.append(
        "  " + path_element(hex_inner_core, fill, elem_id="allen_case_hex_core")
    )

    body = [
        '  <g id="layer_silhouette">',
        *silhouette_elems,
        "  </g>",
        '  <g id="layer_labels">',
        *label_elems,
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 16 — Classic Wooden-Handle Hammer (Martillo de Madera, 100 x 300 mm)
# ---------------------------------------------------------------------------


@register_silhouette("16_martillo")
def build_16_claw_hammer(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build clean, straight 100 x 300 mm classic wooden-handle workshop hammer."""
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    hx = w / 2.0  # 50.0 mm centered handle axis

    # Classic straight steel peen hammer head (100 mm wide x 30 mm tall):
    # Flat square striking face on left, central eye, clean tapered peen wedge on right
    head_pts: list[tuple[float, float, float]] = [
        # Left flat striking face
        (2.0, 6.0, 2.0),
        (22.0, 6.0, 2.0),
        (30.0, 8.5, 2.0),
        # Central eye top flat
        (64.0, 8.5, 2.5),
        # Tapered straight peen wedge on right
        (98.0, 15.5, 2.5),
        (98.0, 24.5, 2.5),
        # Underside of peen returning to central eye collar
        (65.0, 32.0, 2.5),
        (31.0, 32.0, 2.5),
        # Lower striking face
        (22.0, 34.0, 2.0),
        (2.0, 34.0, 2.0),
    ]
    head_d = polygon_path(head_pts, default_radius=2.0)

    # Straight, clean wooden handle (separated by 3.0 mm collar gap at y = 35..38)
    # Tapers subtly from 18 mm near the head to 23 mm at the smoothly rounded bottom end
    handle_pts: list[tuple[float, float, float]] = [
        (hx - 9.0, 38.0, 1.8),
        (hx + 9.0, 38.0, 1.8),
        (hx + 11.5, 286.0, 6.0),
        (hx + 7.5, 298.0, 6.0),
        (hx - 7.5, 298.0, 6.0),
        (hx - 11.5, 286.0, 6.0),
    ]
    handle_d = polygon_path(handle_pts, default_radius=2.0)

    body = [
        '  <g id="layer_silhouette">',
        "  " + path_element(head_d, fill, elem_id="hammer_head"),
        "  " + path_element(handle_d, fill, elem_id="hammer_handle"),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# 17 — Nested Set of 4 Plastic Spatulas (8..15 cm wide x 18 cm tall)
# ---------------------------------------------------------------------------


@register_silhouette("17_juego_espatulas")
def build_17_spatula_set(
    item: dict[str, Any], cfg: dict[str, Any], fill: str
) -> str:
    """Build 1:1 silhouette for the 4-piece hanging spatula set (150 x 180 mm).

    Geometry parameterized from real measurements:
    - Outer largest spatula: 150 mm wide x 180 mm tall.
    - Smallest front stacked spatula: 80 mm wide x 180 mm tall (indicated via
      two symmetric 3.8 mm inner contour grooves so the vinyl stays one single
      connected piece with effortless weeding).
    - Handle: 36 mm wide (3.6 cm) from top down to y = 94 mm (9.4 cm), then
      flaring smoothly out to the full 150 mm blade width.
    - Hanging hole in handle: 13 mm (1.3 cm) diameter positioned 13 mm (1.3 cm)
      below the top edge (center at cy = 19.5 mm).
    """
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    cx = w / 2.0  # 75.0 mm

    handle_w = float(item.get("handle_width_mm", 36.0))
    half_hw = handle_w / 2.0  # 18.0 mm
    flare_y0 = float(item.get("flare_start_y_mm", 94.0))
    flare_y1 = min(h - 44.0, flare_y0 + 38.0)  # 132.0 mm

    hole_top = float(item.get("hole_top_margin_mm", 13.0))
    hole_d = float(item.get("hole_diameter_mm", 13.0))
    hole_r = hole_d / 2.0
    hole_cy = hole_top + hole_r  # 19.5 mm

    # Outer 150 x 180 mm silhouette (clockwise)
    outer_pts: list[tuple[float, float, float]] = [
        # Rounded handle crown at top (y = 0.5, width = 36 mm)
        (cx - half_hw, 0.5, 13.0),
        (cx + half_hw, 0.5, 13.0),
        # Subtle ergonomic grip waist & lower handle neck down to flare_y0 (94 mm)
        (cx + half_hw, 34.0, 6.0),
        (cx + half_hw - 1.4, 62.0, 10.0),
        (cx + half_hw + 0.5, flare_y0, 6.0),
        # Smooth angled shoulder flaring out to full 150 mm blade at y = 132 mm
        (w - 0.5, flare_y1, 5.5),
        # Wide scraping blade down to y = 179.5 mm
        (w - 0.5, h - 0.5, 2.5),
        (0.5, h - 0.5, 2.5),
        (0.5, flare_y1, 5.5),
        # Left angled shoulder returning to handle neck at y = 94 mm
        (cx - half_hw - 0.5, flare_y0, 6.0),
        (cx - half_hw + 1.4, 62.0, 10.0),
        (cx - half_hw, 34.0, 6.0),
    ]
    outer_d = polygon_path(outer_pts, default_radius=2.5)

    # Top handle hanging hole (evenodd counter-clockwise cutout)
    hang_hole = circle_path(cx, hole_cy, hole_r, ccw=True)

    # Symmetric 3.8 mm inner contour grooves hinting the nested 80 mm smallest spatula
    # (stops 9.0 mm above bottom blade edge so vinyl remains 100% single-piece!)
    small_w = float(item.get("smallest_width_mm", 80.0))
    half_sw = small_w / 2.0  # 40.0 mm
    gw = 3.8  # groove width >= 2.4 mm weeding rule
    gy_top = flare_y0 + 14.0  # 108.0 mm
    gy_sh = flare_y1 + 1.0    # 133.0 mm
    gy_bot = h - 9.5          # 170.5 mm

    # Left groove (CCW point order so evenodd subtracts cleanly!)
    lx_in = cx - half_sw         # 35.0 mm
    lx_out = lx_in - gw          # 31.2 mm
    ln_in = cx - half_hw - 3.0   # 54.0 mm
    ln_out = ln_in - gw          # 50.2 mm
    left_groove = polygon_path(
        [
            (ln_out, gy_top, 1.4),
            (lx_out, gy_sh, 2.5),
            (lx_out, gy_bot, 1.6),
            (lx_in, gy_bot, 1.6),
            (lx_in, gy_sh + 1.0, 2.0),
            (ln_in, gy_top, 1.4),
        ],
        default_radius=1.4,
    )

    # Right groove (CCW point order so evenodd subtracts cleanly!)
    rx_in = cx + half_sw         # 115.0 mm
    rx_out = rx_in + gw          # 118.8 mm
    rn_in = cx + half_hw + 3.0   # 96.0 mm
    rn_out = rn_in + gw          # 99.8 mm
    right_groove = polygon_path(
        [
            (rn_in, gy_top, 1.4),
            (rx_in, gy_sh + 1.0, 2.0),
            (rx_in, gy_bot, 1.6),
            (rx_out, gy_bot, 1.6),
            (rx_out, gy_sh, 2.5),
            (rn_out, gy_top, 1.4),
        ],
        default_radius=1.4,
    )

    body = [
        '  <g id="layer_silhouette">',
        "  "
        + path_element(
            f"{outer_d} {hang_hole} {left_groove} {right_groove}",
            fill,
            elem_id="spatula_set_body",
        ),
        "  </g>",
    ]
    return build_svg_document(w, h, body)


# ---------------------------------------------------------------------------
# Batch generation API
# ---------------------------------------------------------------------------


def build_item_svgs(
    item: dict[str, Any], cfg: dict[str, Any]
) -> tuple[str, str]:
    """Build `(editable_svg, cricut_svg)` strings for one `config.json` vinyl item."""
    item_id = str(item["id"])
    builder = SILHOUETTE_BUILDERS.get(item_id)
    if builder is None:
        raise KeyError(f"No silhouette builder registered for vinyl item: {item_id}")
    fill = _color_hex(cfg, item)
    w = float(item["width_mm"])
    h = float(item["height_mm"])
    editable_svg = builder(item, cfg, fill)
    cricut_svg = convert_editable_svg_to_cricut(
        editable_svg,
        w,
        h,
        cfg,
        item_id,
        fallback_color_key=str(item["color_key"]),
    )
    return editable_svg, cricut_svg


def generate_all_silhouettes(
    cfg: dict[str, Any],
    editable_dir: Path,
    cricut_dir: Path,
) -> dict[str, dict[str, Any]]:
    """Generate all 15 editable and Cricut SVGs into their output directories.

    Returns a metadata dictionary keyed by `item_id` containing the generated
    `editable_path`, `cricut_path`, `cricut_svg`, `width_mm`, `height_mm`, and `fill`.
    """
    editable_dir.mkdir(parents=True, exist_ok=True)
    cricut_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, dict[str, Any]] = {}
    for item in cfg["vinyl_items"]:
        item_id = str(item["id"])
        filename = str(item["filename"])
        editable_svg, cricut_svg = build_item_svgs(item, cfg)

        ed_path = editable_dir / filename
        cr_path = cricut_dir / filename
        ed_path.write_text(editable_svg, encoding="utf-8")
        cr_path.write_text(cricut_svg, encoding="utf-8")

        results[item_id] = {
            "item": item,
            "fill": _color_hex(cfg, item),
            "width_mm": float(item["width_mm"]),
            "height_mm": float(item["height_mm"]),
            "editable_path": ed_path,
            "cricut_path": cr_path,
            "editable_svg": editable_svg,
            "cricut_svg": cricut_svg,
        }
    return results

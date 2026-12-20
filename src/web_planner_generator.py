"""Static 1:1 interactive workshop planner generator (`output/web/`).

Builds a zero-backend, subpath-safe and `file://`-safe interactive web app
ready for GitHub Pages (`taller.kidux.org`) or any static web server:
- `output/web/index.html`
- `output/web/styles.css`
- `output/web/app.js`
- `output/web/data/catalog.json`
- `output/web/data/catalog_bundle.js` (`window.TALLER_CATALOG = ...`)
- `output/web/assets/svg/*.svg`
- `output/web/CNAME` (`taller.kidux.org` from `config.json`)
- `output/web/.nojekyll`
- `output/web/README_DEPLOY.md`

Dynamically synchronizes every item in `config["vinyl_items"]`, hardware
accessories, zalati neodymium magnets, and split modular sub-labels (`04` and
`12`) so future tools added to `config.json` appear automatically.
"""

from __future__ import annotations

import json
import re
import unicodedata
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
    snap_fill_to_vinyl_palette,
    translate_path_d,
)


def _slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", norm.lower()).strip("_")


def _is_initial_cut(item: dict[str, Any]) -> bool:
    if "include_in_initial_cut" in item:
        return bool(item["include_in_initial_cut"])
    return bool(item.get("include_in_cricut_sheet", True))


def _extract_svg_inner_paths(cricut_svg: str) -> tuple[str, list[str]]:
    """Extract clean `<path .../>` inner markup and unique hex colors from a Cricut SVG."""
    root = ET.fromstring(cricut_svg)
    parts: list[str] = []
    colors: list[str] = []
    for elem in root.iter():
        tag = elem.tag.split("}", 1)[-1]
        if tag != "path":
            continue
        d = elem.attrib.get("d", "").strip()
        if not d:
            continue
        fill = elem.attrib.get("fill", "#F4B41A").strip()
        fr = elem.attrib.get("fill-rule", "evenodd")
        if fill not in colors:
            colors.append(fill)
        parts.append(f'<path fill="{xml_escape(fill)}" fill-rule="{xml_escape(fr)}" stroke="none" d="{d}"/>')
    return "".join(parts), colors


def _fallback_silhouette_svg(item: dict[str, Any], cfg: dict[str, Any]) -> str:
    """Create a crisp fallback 1:1 silhouette SVG for future config items without a custom builder yet."""
    w = float(item.get("width_mm", 80.0))
    h = float(item.get("height_mm", 160.0))
    ck = str(item.get("color_key", "vinyl_maize_yellow_matte"))
    fill = str(cfg["palette"].get(ck, cfg["palette"]["vinyl_maize_yellow_matte"])["hex"])
    r = min(8.0, w * 0.18, h * 0.18)
    m = 2.0
    x0, y0, x1, y1 = m, m, max(m + 4.0, w - m), max(m + 4.0, h - m)
    d = (
        f"M {fmt(x0 + r)} {fmt(y0)} L {fmt(x1 - r)} {fmt(y0)} "
        f"Q {fmt(x1)} {fmt(y0)} {fmt(x1)} {fmt(y0 + r)} "
        f"L {fmt(x1)} {fmt(y1 - r)} Q {fmt(x1)} {fmt(y1)} {fmt(x1 - r)} {fmt(y1)} "
        f"L {fmt(x0 + r)} {fmt(y1)} Q {fmt(x0)} {fmt(y1)} {fmt(x0)} {fmt(y1 - r)} "
        f"L {fmt(x0)} {fmt(y0 + r)} Q {fmt(x0)} {fmt(y0)} {fmt(x0 + r)} {fmt(y0)} Z"
    )
    return build_svg_document(w, h, [f'  <path fill="{fill}" fill-rule="evenodd" stroke="none" d="{d}"/>'])


def _extract_split_sublabels(
    item: dict[str, Any],
    cricut_svg: str,
    cfg: dict[str, Any],
) -> list[dict[str, Any]]:
    """Split modular strips (`04`, `12`) and 3-zone MoKo kit (`05`) into individual sub-decals."""
    item_id = str(item["id"])
    w = float(item["width_mm"])
    h = float(item["height_mm"])

    if item_id == "05_fondo_caja_moko":
        moko = cfg["parameterized_accessories"]["moko_magnetic_box"]
        protrusion = float(moko["topper_protrusion_above_mm"])
        upper_h = float(moko.get("upper_backplate_height_mm", 45.0))
        zone_defs = [
            ("05_moko_coronacion", "Siluetas Arriba (madera)", "MoKo 1/3 — Siluetas Arriba (madera)", False),
            ("05_moko_respaldo", "Siluetas Abajo (plástico 4,5 cm)", "MoKo 2/3 — Siluetas Abajo (plástico 4,5 cm)", True),
            ("05_moko_frontal", "Frontal Lápices / Peq. Herramientas", "MoKo 3/3 — Frontal 1/4 Lápices + 3/4 Peq. Herramientas", True),
        ]
        buckets: list[list[tuple[str, str, str, tuple[float, float, float, float]]]] = [[], [], []]
        root = ET.fromstring(cricut_svg)
        for elem in root.iter():
            if elem.tag.split("}", 1)[-1] != "path":
                continue
            d = elem.attrib.get("d", "").strip()
            if not d:
                continue
            fr = elem.attrib.get("fill-rule", "evenodd")
            _, snapped_hex = snap_fill_to_vinyl_palette(
                elem.attrib.get("fill"), cfg, fallback_color_key=str(item["color_key"])
            )
            bx0, by0, bx1, by1 = path_d_bbox(d)
            mid_y = (by0 + by1) / 2.0
            z_idx = 0 if mid_y < protrusion + 0.5 else (1 if mid_y < protrusion + upper_h + 0.5 else 2)
            buckets[z_idx].append((d, fr, snapped_hex, (bx0, by0, bx1, by1)))

        sub_items: list[dict[str, Any]] = []
        for z_idx, (sid, lbl, full_name, on_top_hw) in enumerate(zone_defs):
            entries = buckets[z_idx]
            if not entries:
                continue
            min_x = min(e[3][0] for e in entries)
            min_y = min(e[3][1] for e in entries)
            max_x = max(e[3][2] for e in entries)
            max_y = max(e[3][3] for e in entries)
            sw = round(max(1.0, max_x - min_x), 2)
            sh = round(max(1.0, max_y - min_y), 2)
            rel_cx = round((min_x + max_x) / 2.0 - w / 2.0, 2)
            rel_cy = round((min_y + max_y) / 2.0 - h / 2.0, 2)
            parts: list[str] = []
            colors: list[str] = []
            for d, fr, fhex, _ in entries:
                sd = translate_path_d(d, -min_x, -min_y, decimals=2)
                if fhex not in colors:
                    colors.append(fhex)
                parts.append(f'<path fill="{xml_escape(fhex)}" fill-rule="{fr}" stroke="none" d="{sd}"/>')
            sub_items.append(
                {
                    "id": sid,
                    "parent_id": item_id,
                    "label": lbl,
                    "name": full_name,
                    "width_mm": sw,
                    "height_mm": sh,
                    "rel_cx_mm": rel_cx,
                    "rel_cy_mm": rel_cy,
                    "colors": colors,
                    "include_in_initial_cut": _is_initial_cut(item),
                    "overlay_hardware": on_top_hw,
                    "svg_inner": "".join(parts),
                }
            )
        return sub_items

    if item_id == "04_leyenda_destornilladores":
        specs = list(item.get("tip_specs") or [{"label": t} for t in item.get("tip_labels", [])])
        prefix = "04_tip"
        role = "Punta destornillador"
    elif item_id == "12_etiquetas_brocas":
        specs = list(item.get("category_specs") or [{"label": c} for c in item.get("categories", [])])
        prefix = "12_cat"
        role = "Etiqueta brocas"
    else:
        return []

    n = len(specs)
    if n < 2:
        return []

    root = ET.fromstring(cricut_svg)
    buckets: list[list[tuple[str, str, str, tuple[float, float, float, float]]]] = [[] for _ in range(n)]
    slot_w = w / n

    for elem in root.iter():
        if elem.tag.split("}", 1)[-1] != "path":
            continue
        d = elem.attrib.get("d", "").strip()
        if not d:
            continue
        fr = elem.attrib.get("fill-rule", "evenodd")
        _, snapped_hex = snap_fill_to_vinyl_palette(
            elem.attrib.get("fill"), cfg, fallback_color_key=str(item["color_key"])
        )
        bx0, by0, bx1, by1 = path_d_bbox(d)
        mid_x = (bx0 + bx1) / 2.0
        idx = max(0, min(n - 1, int(mid_x // slot_w)))
        buckets[idx].append((d, fr, snapped_hex, (bx0, by0, bx1, by1)))

    sub_items: list[dict[str, Any]] = []
    for idx, spec in enumerate(specs):
        entries = buckets[idx]
        if not entries:
            continue
        lbl = str(spec["label"])
        min_x = min(e[3][0] for e in entries)
        min_y = min(e[3][1] for e in entries)
        max_x = max(e[3][2] for e in entries)
        max_y = max(e[3][3] for e in entries)
        sw = round(max(1.0, max_x - min_x), 2)
        sh = round(max(1.0, max_y - min_y), 2)
        rel_cx = round((min_x + max_x) / 2.0 - w / 2.0, 2)
        rel_cy = round((min_y + max_y) / 2.0 - h / 2.0, 2)

        parts: list[str] = []
        colors: list[str] = []
        for d, fr, fhex, _ in entries:
            sd = translate_path_d(d, -min_x, -min_y, decimals=2)
            if fhex not in colors:
                colors.append(fhex)
            parts.append(f'<path fill="{xml_escape(fhex)}" fill-rule="{fr}" stroke="none" d="{sd}"/>')

        sub_items.append(
            {
                "id": f"{prefix}_{_slugify(lbl)}",
                "parent_id": item_id,
                "label": lbl,
                "name": f"{role}: {lbl}",
                "width_mm": sw,
                "height_mm": sh,
                "rel_cx_mm": rel_cx,
                "rel_cy_mm": rel_cy,
                "colors": colors,
                "include_in_initial_cut": _is_initial_cut(item),
                "svg_inner": "".join(parts),
            }
        )
    return sub_items


def _build_hardware_svg_inner(hw_type: str, w: float, h: float, cfg: dict[str, Any]) -> str:
    """Build crisp 1:1 vector inner SVG markup for physical workshop hardware."""
    acc = cfg["parameterized_accessories"]
    if hw_type == "yeabett_drill_holder":
        yeabett = acc["yeabett_drill_holder"]
        holes = yeabett["mounting_holes_rel_mm"]
        slot_w = float(yeabett.get("slot_width_mm", 45.0))
        bridge_w = float(yeabett.get("bridge_width_mm", 35.0))
        plate_h = 26.0
        parts = [
            f'<rect x="0" y="0" width="{fmt(w)}" height="{fmt(plate_h)}" rx="2.5" fill="#16181A" stroke="#717882" stroke-width="1.3"/>',
            f'<rect x="2" y="{fmt(h - 6.5)}" width="{fmt(w - 4)}" height="4.2" rx="2" fill="#3B4047" stroke="#8B939E" stroke-width="0.9"/>',
        ]
        gx0 = (w - (5.0 * bridge_w + 4.0 * slot_w)) / 2.0
        for bi in range(5):
            lx = gx0 + bi * (bridge_w + slot_w)
            parts.append(
                f'<rect x="{fmt(lx)}" y="{fmt(plate_h - 4)}" width="3.5" height="{fmt(h - plate_h + 1)}" rx="1" fill="#4B525C"/>'
            )
            parts.append(
                f'<rect x="{fmt(lx + bridge_w - 3.5)}" y="{fmt(plate_h - 4)}" width="3.5" height="{fmt(h - plate_h + 1)}" rx="1" fill="#4B525C"/>'
            )
        for i, (hx, hy) in enumerate(holes):
            ring = "#D62828" if i in (0, len(holes) - 1) else "#F4B41A"
            parts.append(
                f'<rect x="{fmt(hx - 6.5)}" y="{fmt(hy - 3.2)}" width="13" height="6.4" rx="3.2" fill="#0B0D0F" stroke="{ring}" stroke-width="1.2"/>'
            )
        return "".join(parts)

    if hw_type == "parfco_screwdriver_holder":
        holes_n = int(acc["parfco_screwdriver_holder"]["holes_count"])
        parts = [
            f'<rect x="0" y="0" width="{fmt(w)}" height="{fmt(h)}" rx="3" fill="#16181A" stroke="#6B7280" stroke-width="1.4"/>',
            f'<rect x="6" y="4" width="{fmt(w - 12)}" height="9" rx="2" fill="#23272C"/>',
        ]
        step = (w - 36.0) / max(1, holes_n - 1)
        for i in range(holes_n):
            hx = 18.0 + i * step
            parts.append(f'<circle cx="{fmt(hx)}" cy="16" r="2.8" fill="#0B0D0F" stroke="#6B7280" stroke-width="0.7"/>')
        parts.append(
            f'<text x="{fmt(w / 2)}" y="{fmt(h - 10)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" '
            f'font-size="9.5" fill="#E5E7EB" text-anchor="middle">PORTADESTORNILLADORES</text>'
        )
        return "".join(parts)

    if hw_type == "magnetic_bar_30cm":
        bar_cfg = acc["magnetic_bar_30cm"]
        active_w = float(bar_cfg.get("active_magnetic_width_mm", 245.0))
        ear_w = float(bar_cfg.get("dead_end_ear_mm", (w - active_w) / 2.0))
        holes_x = bar_cfg.get("mounting_holes_rel_x_mm", [15.0, w - 15.0])
        parts = [
            f'<rect x="0" y="0" width="{fmt(w)}" height="{fmt(h)}" rx="2.5" fill="#16181A" stroke="#6B7280" stroke-width="1.2"/>',
            f'<rect x="{fmt(ear_w)}" y="2.2" width="{fmt(active_w)}" height="{fmt(h - 4.4)}" rx="1.5" fill="#3E4348" stroke="#F4B41A" stroke-opacity="0.6" stroke-width="0.9"/>',
            f'<line x1="{fmt(ear_w)}" y1="0" x2="{fmt(ear_w)}" y2="{fmt(h)}" stroke="#9CA3AF" stroke-width="1" stroke-dasharray="2.5 2"/>',
            f'<line x1="{fmt(w - ear_w)}" y1="0" x2="{fmt(w - ear_w)}" y2="{fmt(h)}" stroke="#9CA3AF" stroke-width="1" stroke-dasharray="2.5 2"/>',
        ]
        for rx in holes_x:
            parts.append(f'<circle cx="{fmt(float(rx))}" cy="{fmt(h / 2)}" r="3.4" fill="#0B0D0F" stroke="#9CA3AF" stroke-width="1.0"/>')
        parts.append(
            f'<text x="{fmt(w / 2)}" y="{fmt(h / 2 + 3.0)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" '
            f'font-size="8.6" fill="#F4F4F0" text-anchor="middle">BARRA MAGNÉTICA</text>'
        )
        return "".join(parts)

    if hw_type == "moko_magnetic_box":
        moko = acc["moko_magnetic_box"]
        upper_h = float(moko.get("upper_backplate_height_mm", 45.0))
        front_h = float(moko.get("front_pocket_height_mm", h - upper_h))
        left_ratio = float(moko.get("left_compartment_ratio", 0.25))
        parts = [
            f'<rect x="0" y="0" width="{fmt(w)}" height="{fmt(upper_h + 4)}" rx="5" fill="#1C1F23" stroke="#717882" stroke-width="1.3"/>',
            f'<rect x="0" y="{fmt(upper_h)}" width="{fmt(w)}" height="{fmt(front_h)}" rx="5" fill="#121417" stroke="#9CA3AF" stroke-width="1.5"/>',
            f'<line x1="2" y1="{fmt(upper_h)}" x2="{fmt(w - 2)}" y2="{fmt(upper_h)}" stroke="#9CA3AF" stroke-width="1.6"/>',
            f'<line x1="{fmt(w * left_ratio)}" y1="3" x2="{fmt(w * left_ratio)}" y2="{fmt(upper_h - 2)}" stroke="#4B5563" stroke-width="1.2" stroke-dasharray="3 2.5"/>',
        ]
        return "".join(parts)

    # Zalati round neodymium countersunk magnet (16 mm)
    r = w / 2.0
    return (
        f'<circle cx="{fmt(r)}" cy="{fmt(r)}" r="{fmt(r - 0.6)}" fill="#16181A" stroke="#F4B41A" stroke-width="1.4"/>'
        f'<circle cx="{fmt(r)}" cy="{fmt(r)}" r="2.8" fill="#D1D5DB" stroke="#111827" stroke-width="0.6"/>'
    )


def build_web_catalog_data(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble the complete catalog dictionary dynamically from `config.json` + SVGs."""
    silhouettes_meta = silhouettes_meta or {}
    panels = cfg["panels"]
    acc = cfg["parameterized_accessories"]
    panel_offsets = {p["id"]: float(p["offset_x_mm"]) for p in panels["definitions"]}

    # 1. Vinyl items (100% dynamic from config["vinyl_items"])
    vinyl_catalog: list[dict[str, Any]] = []
    sublabel_catalog: list[dict[str, Any]] = []
    initial_placements: list[dict[str, Any]] = []

    header_panel_id = "panel_2"
    for item in cfg["vinyl_items"]:
        item_id = str(item["id"])
        meta = silhouettes_meta.get(item_id)
        if meta and meta.get("cricut_svg"):
            cricut_svg = str(meta["cricut_svg"])
        else:
            cricut_svg = _fallback_silhouette_svg(item, cfg)

        svg_inner, colors = _extract_svg_inner_paths(cricut_svg)
        w = float(item["width_mm"])
        h = float(item["height_mm"])
        preinstalled = bool(item.get("preinstalled", False))
        in_initial = _is_initial_cut(item)
        is_new = bool(item.get("is_new", False))
        pid = str(item.get("panel_id", "panel_1"))
        if preinstalled and item_id == "01_cabecera_el_taller_de":
            header_panel_id = pid

        subs = _extract_split_sublabels(item, cricut_svg, cfg)
        for s in subs:
            sublabel_catalog.append(s)

        if preinstalled:
            status = "preinstalled"
        elif in_initial:
            status = "initial_pack"
        else:
            status = "on_demand"

        # For 05_fondo_caja_moko, also export split svg_topper_inner (behind box) & svg_front_inner (on top of plastic)
        svg_overlay_inner = ""
        svg_base_inner = svg_inner
        if item_id == "05_fondo_caja_moko":
            moko_prot = float(acc["moko_magnetic_box"]["topper_protrusion_above_mm"])
            base_p, over_p = [], []
            r_tmp = ET.fromstring(cricut_svg)
            for el in r_tmp.iter():
                if el.tag.split("}", 1)[-1] != "path":
                    continue
                d_str = el.attrib.get("d", "").strip()
                if not d_str:
                    continue
                f_str = el.attrib.get("fill", "#F4B41A").strip()
                fr_str = el.attrib.get("fill-rule", "evenodd")
                ptag = f'<path fill="{xml_escape(f_str)}" fill-rule="{xml_escape(fr_str)}" stroke="none" d="{d_str}"/>'
                _, by0, _, by1 = path_d_bbox(d_str)
                if (by0 + by1) / 2.0 >= moko_prot + 0.5:
                    over_p.append(ptag)
                else:
                    base_p.append(ptag)
            svg_base_inner = "".join(base_p)
            svg_overlay_inner = "".join(over_p)

        vinyl_catalog.append(
            {
                "id": item_id,
                "kind": "vinyl",
                "filename": str(item.get("filename", f"{item_id}.svg")),
                "name": str(item["name"]),
                "width_mm": w,
                "height_mm": h,
                "colors": colors,
                "preinstalled": preinstalled,
                "include_in_initial_cut": in_initial,
                "is_new": is_new,
                "status": status,
                "default_panel_id": pid,
                "default_x_mm": float(item.get("x_mm", 20.0)),
                "default_y_mm": float(item.get("y_mm", 20.0)),
                "split_ids": [s["id"] for s in subs],
                "svg_inner": svg_inner,
                "svg_base_inner": svg_base_inner,
                "svg_overlay_inner": svg_overlay_inner,
                "cricut_svg": cricut_svg,
            }
        )

        # Default orientative manual layout includes every item in config["vinyl_items"]
        ox = panel_offsets.get(pid, 0.0)
        initial_placements.append(
            {
                "uid": f"v_{item_id}",
                "def_id": item_id,
                "kind": "vinyl",
                "cx": round(ox + float(item.get("x_mm", 20.0)) + w / 2.0, 2),
                "cy": round(float(item.get("y_mm", 20.0)) + h / 2.0, 2),
                "angle": 0,
                "flipX": False,
            }
        )

    # 2. Physical hardware items + 12 zalati neodymium magnets
    hardware_catalog: list[dict[str, Any]] = []
    yeabett = acc["yeabett_drill_holder"]
    parfco = acc["parfco_screwdriver_holder"]
    zalati = acc["zalati_neodymium_magnets"]

    for hw in cfg["hardware_placement"]:
        hid = str(hw["id"])
        htype = str(hw["type"])
        w = float(hw["width_mm"])
        h = float(hw["height_mm"])
        pid = str(hw["panel_id"])
        ox = panel_offsets.get(pid, 0.0)

        clearance: dict[str, float] = {}
        if htype == "yeabett_drill_holder":
            clearance = {
                "below_mm": float(yeabett.get("hanging_drills_clearance_below_mm", 180.0)),
                "label": "4 taladros colgados (18 cm)",
            }
        elif htype == "parfco_screwdriver_holder":
            clearance = {
                "above_mm": float(parfco.get("handles_clearance_above_mm", 98.0)),
                "below_mm": float(parfco.get("shafts_clearance_below_mm", 148.0)),
                "label": "Mangos (9,8 cm) + varillas (14,8 cm)",
            }

        hardware_catalog.append(
            {
                "id": hid,
                "kind": "hardware",
                "hw_type": htype,
                "name": str(hw["label"]),
                "width_mm": w,
                "height_mm": h,
                "max_qty": 1,
                "clearance": clearance,
                "mounts_over_top_wall_screws": bool(
                    htype == "yeabett_drill_holder" and yeabett.get("mounts_over_top_wall_screws", False)
                ),
                "outer_holes_spacing_mm": float(yeabett.get("outer_holes_spacing_mm", 355.0))
                if htype == "yeabett_drill_holder"
                else 0.0,
                "svg_inner": _build_hardware_svg_inner(htype, w, h, cfg),
            }
        )

        initial_placements.append(
            {
                "uid": f"h_{hid}",
                "def_id": hid,
                "kind": "hardware",
                "cx": round(ox + float(hw["x_mm"]) + w / 2.0, 2),
                "cy": round(float(hw["y_mm"]) + h / 2.0, 2),
                "angle": 0,
                "flipX": False,
            }
        )

    # Zalati neodymium magnets (up to 12 placeable)
    z_diam = float(zalati.get("diameter_mm", 16.0))
    z_count = int(zalati.get("count", 12))
    hardware_catalog.append(
        {
            "id": "hw_zalati_magnet",
            "kind": "hardware",
            "hw_type": "zalati_magnet",
            "name": f"Imán Neodimio Zalati (Ø {z_diam:.0f} mm)",
            "width_mm": z_diam,
            "height_mm": z_diam,
            "max_qty": z_count,
            "clearance": {},
            "mounts_over_top_wall_screws": False,
            "outer_holes_spacing_mm": 0.0,
            "svg_inner": _build_hardware_svg_inner("zalati_magnet", z_diam, z_diam, cfg),
        }
    )

    for idx_m, smag in enumerate(zalati.get("stabilizer_magnets_example", [])):
        ox = panel_offsets.get(str(smag["panel_id"]), 0.0)
        initial_placements.append(
            {
                "uid": f"h_zalati_{idx_m + 1}",
                "def_id": "hw_zalati_magnet",
                "kind": "hardware",
                "cx": round(ox + float(smag["cx_mm"]), 2),
                "cy": round(float(smag["cy_mm"]), 2),
                "angle": 0,
                "flipX": False,
            }
        )

    # Build clean public catalog object (omitting raw cricut_svg from JSON bundle to keep size lean)
    public_vinyls = [{k: v for k, v in vc.items() if k != "cricut_svg"} for vc in vinyl_catalog]

    return {
        "project": {
            "title_top": cfg["project"]["title_top"],
            "title_main": cfg["project"]["title_main"],
            "full_title": cfg["project"]["full_title"],
            "web_domain": cfg["project"].get("web_domain", "taller.kidux.org"),
            "web_url": cfg["project"].get("web_url", "https://taller.kidux.org"),
            "version": cfg["project"].get("version", "1.2.0"),
            "layout_disclaimer": cfg["project"]["layout_disclaimer"],
        },
        "palette": {k: v["hex"] for k, v in cfg["palette"].items()},
        "panels": panels,
        "header_default_panel_id": header_panel_id,
        "vinyl_items": public_vinyls,
        "sublabel_items": sublabel_catalog,
        "hardware_items": hardware_catalog,
        "default_layout": {
            "headerPanelId": header_panel_id,
            "items": initial_placements,
            "customDefs": [],
        },
        "_raw_svgs": {vc["filename"]: vc["cricut_svg"] for vc in vinyl_catalog},
    }


def _build_index_html(cfg: dict[str, Any]) -> str:
    domain = xml_escape(str(cfg["project"].get("web_domain", "taller.kidux.org")))
    full_title = xml_escape(str(cfg["project"]["full_title"]))
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex, nocache" />
  <meta name="googlebot" content="noindex, nofollow, noarchive, nosnippet, noimageindex" />
  <meta name="bingbot" content="noindex, nofollow, noarchive, nosnippet" />
  <meta name="gptbot" content="noindex, nofollow" />
  <meta name="ccbot" content="noindex, nofollow" />
  <meta name="anthropic-ai" content="noindex, nofollow" />
  <meta name="perplexitybot" content="noindex, nofollow" />
  <title>Configurador 1:1 — {full_title} ({domain})</title>
  <link rel="stylesheet" href="./styles.css" />
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="brand-badge">1:1</div>
      <div>
        <div class="brand-title"><span class="red">EL TALLER DE</span> <span class="white">CARLOS</span></div>
        <div class="brand-sub">Planificador Interactivo Modular · 161,8 × 80 cm · <span id="domainBadge">{domain}</span></div>
      </div>
    </div>

    <div class="toolbar">
      <label class="ctrl-group" title="Elige en qué tablero va el rótulo preinstalado">
        <span class="ctrl-label">Cabecera</span>
        <select id="headerPanelSelect">
          <option value="panel_1">Panel 1</option>
          <option value="panel_2" selected>Panel 2</option>
          <option value="panel_3">Panel 3</option>
          <option value="panel_4">Panel 4</option>
        </select>
      </label>

      <label class="ctrl-group" title="Rejilla visual de referencia">
        <span class="ctrl-label">Rejilla</span>
        <select id="gridSelect">
          <option value="0">Sin rejilla</option>
          <option value="10" selected>1 cm</option>
          <option value="50">5 cm</option>
        </select>
      </label>

      <button id="btnClearance" class="btn btn-toggle active" title="Mostrar espacio de taladros y destornilladores reales">
        <span class="dot"></span> Espacio herramientas
      </button>
      <div class="tooltip-wrap">
        <button id="btnXray" class="btn btn-toggle" type="button" aria-describedby="xrayTooltip">
          Rayos X
        </button>
        <div id="xrayTooltip" class="hover-tooltip" role="tooltip">
          <strong>Modo Rayos X</strong>
          Vuelve semitransparentes los soportes físicos (barras magnéticas, rejilla de taladros, portadestornilladores y caja MoKo) y permite hacer clic a través de ellos para ver, seleccionar y ajustar con precisión los vinilos que quedan debajo.
        </div>
      </div>

      <div class="btn-group">
        <button id="btnUndo" class="btn" title="Deshacer (Ctrl/Cmd+Z)">↶</button>
        <button id="btnRedo" class="btn" title="Rehacer (Ctrl/Cmd+Y)">↷</button>
      </div>

      <div class="btn-group">
        <button id="btnZoomOut" class="btn" title="Alejar">−</button>
        <button id="btnZoomFit" class="btn" title="Ajustar a pantalla">Ajustar</button>
        <button id="btnZoomIn" class="btn" title="Acercar">+</button>
      </div>

      <div class="btn-group actions-right">
        <button id="btnExample" class="btn" title="Cargar la propuesta orientativa del manual">Ejemplo</button>
        <button id="btnClear" class="btn" title="Dejar solo los 4 paneles y el título preinstalado">Vaciar</button>
        <button id="btnDimensions" class="btn btn-accent" title="Ver tabla de cotas en cm para taladrar y pegar">Cotas de Montaje</button>
        <button id="btnExportPng" class="btn" title="Descargar imagen PNG de alta resolución">PNG</button>
        <button id="btnShare" class="btn btn-primary" title="Copiar enlace de tu diseño para mandar por WhatsApp">Compartir</button>
      </div>
    </div>
  </header>

  <div class="workspace">
    <!-- Left Catalog Drawer -->
    <aside class="sidebar" id="catalogSidebar">
      <div class="sidebar-header">
        <h2>Catálogo de Piezas</h2>
        <span class="pill-count" id="placedCounter">0 colocadas</span>
      </div>

      <div class="tabs" role="tablist">
        <button class="tab active" data-tab="tools">Herramientas</button>
        <button class="tab" data-tab="hardware">Soportes</button>
        <button class="tab" data-tab="custom">+ Propia</button>
      </div>

      <div id="catalogDragHint" class="catalog-drag-hint">
        <span class="drag-hint-icon" aria-hidden="true">✋</span>
        <span>Arrastra para colocar en el panel</span>
      </div>

      <div id="catalogList" class="catalog-list"></div>

      <form id="customToolForm" class="custom-form hidden">
        <h3>Crear herramienta propia (1:1)</h3>
        <p class="form-hint">Crea una silueta a escala real de cualquier herramienta tuya (sargento, nivel, dinamométrica...). Se guardará en tu navegador lista para arrastrar al panel.</p>
        <label>
          <span>Nombre de la herramienta</span>
          <input type="text" id="customName" placeholder="Ej: Sargento 45 cm" maxlength="40" required />
        </label>
        <div class="form-row">
          <label>
            <span>Ancho (cm)</span>
            <input type="number" id="customWidth" value="8" min="1.5" max="39" step="0.5" required />
          </label>
          <label>
            <span>Alto (cm)</span>
            <input type="number" id="customHeight" value="35" min="1.5" max="78" step="0.5" required />
          </label>
        </div>
        <div class="form-row">
          <label>
            <span>Forma</span>
            <select id="customShape">
              <option value="rect">Rectángulo técnico</option>
              <option value="vertical">Silueta vertical</option>
              <option value="horizontal">Silueta horizontal</option>
            </select>
          </label>
          <label>
            <span>Color vinilo</span>
            <select id="customColor">
              <option value="#F4B41A">Amarillo Maíz</option>
              <option value="#F4F4F0">Blanco Mate</option>
              <option value="#D62828">Rojo Mate</option>
            </select>
          </label>
        </div>
        <button type="submit" class="btn btn-primary full-width">+ Guardar herramienta</button>
        <div id="customSavedList" class="custom-saved-list"></div>
      </form>
    </aside>

    <!-- Center Interactive 1:1 Canvas -->
    <main class="stage-wrap">
      <div class="status-ribbon" id="statusRibbon">
        <span class="status-info" id="statusSummary">Arrastra o gira libremente cualquier soporte y herramienta · Escala real 1:1 (4 paneles de 39,7 × 80 cm + juntas de 1 cm)</span>
        <div class="status-right-meta">
          <span class="save-badge" id="saveStatusBadge" title="Todas las posiciones y herramientas creadas se guardan automáticamente en este navegador">✓ Guardado en navegador</span>
          <span class="status-alerts" id="globalAlertsBadge"></span>
        </div>
      </div>

      <div class="canvas-viewport" id="canvasViewport">
        <div class="canvas-inner" id="canvasInner">
          <svg id="plannerSvg" xmlns="http://www.w3.org/2000/svg" viewBox="-50 -70 1718 930"></svg>
          <!-- Floating quick action bar over selected piece -->
          <div id="floatingBar" class="floating-bar hidden">
            <button data-act="rot-90" title="Girar -90° (Shift+R)">↺ −90°</button>
            <button data-act="rot+90" title="Girar +90° (R)">↻ +90°</button>
            <button data-act="rot180" title="Girar 180°">180°</button>
            <button data-act="flip" title="Voltear horizontalmente (Espejo)">⇄ Espejo</button>
            <button data-act="split" id="fbSplitBtn" class="hidden" title="Separar en etiquetas independientes">✂ Separar</button>
            <button data-act="remove" class="danger" title="Devolver al cajón (Supr)">✕</button>
          </div>
        </div>
      </div>
    </main>

    <!-- Right Inspector Panel -->
    <aside class="inspector" id="inspectorPanel">
      <div class="inspector-header">
        <h2>Inspector de Pieza</h2>
      </div>
      <div id="inspectorEmpty" class="inspector-empty">
        <p><strong>Toca o haz clic</strong> sobre cualquier soporte o vinilo del panel para:</p>
        <ul>
          <li>Ver y editar sus cotas exactas <strong>X / Y en cm</strong> desde el borde del tablero.</li>
          <li><strong>Rotar libremente (0°–360°)</strong> desde el tirador circular <strong>⟳</strong>, con botones rápidos o la tecla <code>R</code>.</li>
          <li>Voltear en <strong>espejo</strong>, separar etiquetas o devolver al cajón.</li>
        </ul>
        <div class="tip-box">
          <strong>Atajos:</strong> Flechas <code>±5 mm</code> (<code>Shift</code> <code>±1 mm</code>) · <code>R</code> girar <code>+90°</code> · <code>Supr</code> quitar · <code>Ctrl/Cmd+Z</code> deshacer.
        </div>
      </div>

      <div id="inspectorContent" class="inspector-content hidden">
        <div class="insp-title-row">
          <span class="insp-badge" id="inspBadge">Vinilo</span>
          <h3 id="inspName">—</h3>
        </div>
        <div class="insp-meta" id="inspPanelInfo">Panel 1 · 10,0 × 20,0 cm</div>

        <div id="inspAlerts" class="insp-alerts"></div>

        <div class="insp-section">
          <div class="insp-section-title">Posición exacta en el panel (borde rotado)</div>
          <div class="coord-grid">
            <label>
              <span>X izq. (cm)</span>
              <input type="number" id="inspX" step="0.1" />
            </label>
            <label>
              <span>Y sup. (cm)</span>
              <input type="number" id="inspY" step="0.1" />
            </label>
          </div>
          <div class="coord-mm-readout" id="inspMmReadout">X: 0 mm · Y: 0 mm · Ocupación: 0 × 0 mm</div>
        </div>

        <div class="insp-section">
          <div class="insp-section-title">Rotación y Orientación (desde el centro)</div>
          <div class="rot-quick-row">
            <button class="btn-sm" id="inspRotM90">↺ −90°</button>
            <button class="btn-sm" id="inspRotP90">↻ +90°</button>
            <button class="btn-sm" id="inspRot180">180°</button>
            <button class="btn-sm" id="inspRotReset">0°</button>
          </div>
          <div class="rot-fine-row">
            <button class="btn-sm" id="inspRotM15">−15°</button>
            <input type="range" id="inspAngleRange" min="0" max="359" step="1" value="0" />
            <button class="btn-sm" id="inspRotP15">+15°</button>
          </div>
          <div class="rot-num-row">
            <label class="inline-num">
              <span>Ángulo (°)</span>
              <input type="number" id="inspAngleNum" min="0" max="359" step="1" value="0" />
            </label>
            <button class="btn-sm" id="inspFlipBtn">⇄ Espejo</button>
          </div>
        </div>

        <div class="insp-actions">
          <button id="inspSplitBtn" class="btn btn-accent full-width hidden">✂ Separar en etiquetas individuales</button>
          <button id="inspDuplicateBtn" class="btn full-width hidden">+ Duplicar pieza</button>
          <button id="inspRemoveBtn" class="btn btn-danger full-width">Devolver al cajón</button>
        </div>
      </div>
    </aside>
  </div>

  <!-- Modal: Hoja de Cotas de Montaje -->
  <div id="dimensionsModal" class="modal hidden" role="dialog" aria-modal="true">
    <div class="modal-card modal-wide">
      <div class="modal-head">
        <div>
          <h2>Hoja de Cotas de Mi Diseño (Escala 1:1)</h2>
          <p>Medidas exactas en <strong>cm</strong> desde el borde izquierdo (X) y superior (Y) de cada tablero (incluyendo rotación).</p>
        </div>
        <div class="modal-head-actions">
          <button id="btnPrintDimensions" class="btn btn-primary">Imprimir / Guardar PDF</button>
          <button class="btn modal-close" data-close="dimensionsModal">Cerrar</button>
        </div>
      </div>
      <div id="dimensionsBody" class="modal-body"></div>
    </div>
  </div>

  <!-- Modal: Compartir Enlace WhatsApp -->
  <div id="shareModal" class="modal hidden" role="dialog" aria-modal="true">
    <div class="modal-card">
      <div class="modal-head">
        <div>
          <h2>Compartir Tu Diseño</h2>
          <p>Envía este enlace por WhatsApp para compartir tu distribución exacta o abrirla desde otro dispositivo.</p>
        </div>
        <button class="btn modal-close" data-close="shareModal">Cerrar</button>
      </div>
      <div class="modal-body">
        <div class="share-url-row">
          <input type="text" id="shareUrlInput" readonly />
          <button id="btnCopyShareUrl" class="btn btn-primary">Copiar enlace</button>
        </div>
        <div id="shareSummaryBox" class="share-summary"></div>
        <div class="share-cta-row">
          <a id="btnWhatsAppShare" class="btn btn-whatsapp" target="_blank" rel="noopener">Enviar por WhatsApp</a>
        </div>
      </div>
    </div>
  </div>

  <div id="dragGhost" class="drag-ghost hidden" aria-hidden="true"></div>
  <div id="toast" class="toast hidden"></div>

  <script src="./data/catalog_bundle.js"></script>
  <script src="./app.js"></script>
</body>
</html>
"""


def _build_styles_css() -> str:
    return """:root {
  --gris-gu: #2B2E31;
  --gris-dark: #191B1E;
  --gris-panel: #222529;
  --gris-border: #383D44;
  --amarillo: #F4B41A;
  --rojo: #D62828;
  --blanco: #F4F4F0;
  --verde: #22C55E;
  --texto: #F3F4F6;
  --muted: #9CA3AF;
  --bg: #121417;
}

* { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  height: 100%;
  font-family: "Helvetica Neue", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  background: var(--bg);
  color: var(--texto);
  overflow: hidden;
}

.hidden { display: none !important; }

/* Top Industrial Toolbar */
.topbar {
  background: var(--gris-dark);
  border-bottom: 3px solid var(--amarillo);
  padding: 8px 14px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  z-index: 20;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-badge {
  background: var(--amarillo);
  color: var(--gris-dark);
  font-weight: 900;
  font-size: 13px;
  padding: 5px 7px;
  border-radius: 5px;
  letter-spacing: 0.5px;
}

.brand-title {
  font-weight: 900;
  font-size: 16px;
  letter-spacing: 1px;
  line-height: 1.1;
}

.brand-title .red { color: var(--rojo); }
.brand-title .white { color: var(--blanco); }

.brand-sub {
  font-size: 11px;
  color: var(--muted);
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.ctrl-group {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: var(--gris-panel);
  border: 1px solid var(--gris-border);
  border-radius: 6px;
  padding: 3px 7px;
  font-size: 12px;
}

.ctrl-label {
  color: var(--muted);
  font-weight: 600;
  font-size: 11px;
  text-transform: uppercase;
}

select, input[type="text"], input[type="number"] {
  background: #141619;
  color: var(--texto);
  border: 1px solid var(--gris-border);
  border-radius: 5px;
  padding: 4px 6px;
  font-size: 12px;
  font-family: inherit;
}

.ctrl-group select {
  border: none;
  background: transparent;
  padding: 2px 2px;
  font-weight: 700;
  cursor: pointer;
}

.btn {
  background: var(--gris-panel);
  color: var(--texto);
  border: 1px solid var(--gris-border);
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  transition: background 0.15s, border-color 0.15s, color 0.15s;
  text-decoration: none;
}

.btn:hover { background: #2D3238; border-color: #525965; }
.btn:disabled { opacity: 0.4; cursor: not-allowed; }

.btn-primary {
  background: var(--amarillo);
  color: #111315;
  border-color: var(--amarillo);
  font-weight: 800;
}
.btn-primary:hover { background: #f7c342; }

.btn-accent {
  background: #2C333C;
  border-color: var(--amarillo);
  color: var(--amarillo);
}
.btn-accent:hover { background: #363F4B; }

.btn-danger {
  background: rgba(214, 40, 40, 0.16);
  border-color: var(--rojo);
  color: #FCA5A5;
}
.btn-danger:hover { background: var(--rojo); color: #fff; }

.btn-whatsapp {
  background: #16A34A;
  border-color: #16A34A;
  color: #fff;
  font-weight: 700;
}
.btn-whatsapp:hover { background: #15803D; }

.btn-toggle.active {
  background: rgba(244, 180, 26, 0.16);
  border-color: var(--amarillo);
  color: var(--amarillo);
}
.btn-toggle .dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}

/* Hover Tooltip for X-Ray & Controls */
.tooltip-wrap {
  position: relative;
  display: inline-flex;
}

.hover-tooltip {
  position: absolute;
  top: calc(100% + 8px);
  left: 50%;
  transform: translateX(-50%) translateY(-4px);
  width: 280px;
  background: #14161A;
  color: var(--texto);
  border: 1px solid var(--amarillo);
  border-radius: 8px;
  padding: 9px 11px;
  font-size: 11.5px;
  line-height: 1.42;
  font-weight: 500;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.72);
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  transition: opacity 0.14s ease, transform 0.14s ease, visibility 0.14s;
  z-index: 60;
}

.hover-tooltip strong {
  display: block;
  color: var(--amarillo);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.4px;
  margin-bottom: 3px;
}

.hover-tooltip::before {
  content: "";
  position: absolute;
  top: -6px;
  left: 50%;
  transform: translateX(-50%) rotate(45deg);
  width: 10px;
  height: 10px;
  background: #14161A;
  border-left: 1px solid var(--amarillo);
  border-top: 1px solid var(--amarillo);
}

.tooltip-wrap:hover .hover-tooltip,
.tooltip-wrap:focus-within .hover-tooltip {
  opacity: 1;
  visibility: visible;
  transform: translateX(-50%) translateY(0);
}

.btn-group {
  display: inline-flex;
  gap: 3px;
}

.btn-sm {
  background: #282C32;
  color: var(--texto);
  border: 1px solid var(--gris-border);
  border-radius: 5px;
  padding: 5px 7px;
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}
.btn-sm:hover { border-color: var(--amarillo); color: var(--amarillo); }

.full-width { width: 100%; }

/* 3-Column Studio Workspace */
.workspace {
  display: grid;
  grid-template-columns: 278px 1fr 272px;
  height: calc(100vh - 59px);
}

/* Left Sidebar */
.sidebar, .inspector {
  background: var(--gris-dark);
  border-right: 1px solid var(--gris-border);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.inspector {
  border-right: none;
  border-left: 1px solid var(--gris-border);
}

.sidebar-header, .inspector-header {
  padding: 11px 12px 9px;
  border-bottom: 1px solid var(--gris-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.sidebar-header h2, .inspector-header h2 {
  margin: 0;
  font-size: 13px;
  text-transform: uppercase;
  letter-spacing: 0.8px;
  color: var(--blanco);
}

.pill-count {
  background: var(--gris-panel);
  border: 1px solid var(--gris-border);
  color: var(--amarillo);
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
}

.tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 4px;
  padding: 7px 8px;
  background: #141619;
  border-bottom: 1px solid var(--gris-border);
}

.catalog-drag-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 7px 10px;
  background: rgba(244, 180, 26, 0.12);
  border-bottom: 1px solid rgba(244, 180, 26, 0.35);
  color: var(--amarillo);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.2px;
  user-select: none;
  transition: background 0.18s, transform 0.18s;
}

.catalog-drag-hint.pulse {
  animation: hintPulse 0.55s ease;
}

@keyframes hintPulse {
  0% { background: rgba(244, 180, 26, 0.12); transform: scale(1); }
  40% { background: rgba(244, 180, 26, 0.34); transform: scale(1.02); }
  100% { background: rgba(244, 180, 26, 0.12); transform: scale(1); }
}

.drag-hint-icon {
  font-size: 13px;
  line-height: 1;
}

.tab {
  background: transparent;
  color: var(--muted);
  border: 1px solid transparent;
  border-radius: 5px;
  padding: 6px 3px;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
}

.tab.active {
  background: var(--gris-gu);
  color: var(--amarillo);
  border-color: var(--amarillo);
}

.catalog-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.cat-card {
  background: var(--gris-panel);
  border: 1px solid var(--gris-border);
  border-radius: 7px;
  padding: 8px;
  display: grid;
  grid-template-columns: 54px 1fr auto;
  gap: 9px;
  align-items: center;
  cursor: grab;
  user-select: none;
  touch-action: pan-y;
  transition: border-color 0.15s, transform 0.12s, opacity 0.15s;
}

.cat-card:active {
  cursor: grabbing;
}

.cat-card:hover {
  border-color: var(--amarillo);
  transform: translateY(-1px);
}

.cat-card.is-maxed {
  cursor: not-allowed;
  opacity: 0.55;
}

.cat-grip {
  color: var(--muted);
  font-size: 15px;
  line-height: 1;
  opacity: 0.65;
  padding-left: 2px;
}

.cat-card:hover .cat-grip {
  color: var(--amarillo);
  opacity: 1;
}

.cat-del-btn {
  background: transparent;
  border: 1px solid transparent;
  color: var(--muted);
  border-radius: 4px;
  padding: 2px 5px;
  font-size: 11px;
  cursor: pointer;
}
.cat-del-btn:hover {
  color: #FCA5A5;
  border-color: var(--rojo);
  background: rgba(214, 40, 40, 0.16);
}

body.is-dragging-catalog,
body.is-dragging-catalog * {
  cursor: grabbing !important;
  user-select: none !important;
}

.drag-ghost {
  position: fixed;
  left: 0;
  top: 0;
  transform: translate(-50%, -50%);
  pointer-events: none;
  z-index: 120;
  opacity: 0.88;
  filter: drop-shadow(0 10px 22px rgba(0, 0, 0, 0.72));
  border: 1.5px dashed var(--amarillo);
  border-radius: 4px;
  background: rgba(244, 180, 26, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
}

.drag-ghost.outside-stage {
  opacity: 0.48;
  border-color: var(--muted);
  background: rgba(156, 163, 175, 0.08);
}

.drag-ghost svg {
  width: 100%;
  height: 100%;
  display: block;
}

.canvas-viewport.drop-ready {
  box-shadow: inset 0 0 0 2px rgba(244, 180, 26, 0.45);
}

.cat-card.is-placed {
  border-color: rgba(34, 197, 94, 0.55);
  background: rgba(34, 197, 94, 0.06);
}

.cat-thumb {
  width: 54px;
  height: 46px;
  background: var(--gris-gu);
  border-radius: 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 4px;
  border: 1px solid #3A3F46;
}

.cat-thumb svg {
  max-width: 100%;
  max-height: 100%;
}

.cat-info { min-width: 0; }
.cat-name {
  font-size: 12px;
  font-weight: 700;
  color: var(--blanco);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.cat-dims {
  font-size: 11px;
  color: var(--muted);
  margin: 2px 0 4px;
}
.cat-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.badge {
  font-size: 9.5px;
  font-weight: 800;
  padding: 1.5px 5px;
  border-radius: 4px;
  text-transform: uppercase;
  letter-spacing: 0.3px;
}
.badge-kit { background: rgba(244, 180, 26, 0.18); color: var(--amarillo); }
.badge-vale { background: rgba(59, 130, 246, 0.22); color: #93C5FD; }
.badge-new { background: var(--rojo); color: #fff; }
.badge-placed { background: rgba(34, 197, 94, 0.2); color: #86EFAC; }
.badge-hw { background: #374151; color: #E5E7EB; }

/* Custom tool form */
.custom-form {
  padding: 10px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.custom-form h3 { margin: 0; font-size: 13px; color: var(--amarillo); }
.form-hint { margin: 0; font-size: 11.5px; color: var(--muted); line-height: 1.4; }
.custom-form label { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--muted); font-weight: 600; }
.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.custom-saved-list { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }

/* Center Stage */
.stage-wrap {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background: radial-gradient(circle at 50% 45%, #1E2228 0%, #101215 100%);
}

.status-ribbon {
  background: #171A1E;
  border-bottom: 1px solid var(--gris-border);
  padding: 6px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 11.5px;
}
.status-info { color: var(--muted); }
.status-right-meta {
  display: flex;
  align-items: center;
  gap: 12px;
}
.save-badge {
  color: #9CA3AF;
  font-size: 11px;
  font-weight: 600;
  transition: color 0.25s;
}
.save-badge.just-saved {
  color: #4ADE80;
}
.status-alerts { font-weight: 700; }
.status-alerts.has-warn { color: #FBBF24; }
.status-alerts.all-ok { color: #4ADE80; }

.canvas-viewport {
  flex: 1;
  overflow: auto;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
}

.canvas-inner {
  position: relative;
  display: inline-block;
  transform-origin: top left;
}

#plannerSvg {
  display: block;
  user-select: none;
  touch-action: none;
  filter: drop-shadow(0 14px 36px rgba(0, 0, 0, 0.65));
}

.item-group { cursor: grab; }
.item-group:active { cursor: grabbing; }
.item-group.preinstalled-item { cursor: default; }
.xray-mode .hardware-layer-group { opacity: 0.14; pointer-events: none; }
.rot-handle { cursor: grab; }
.rot-handle:active { cursor: grabbing; }

/* Floating Quick Action Bar */
.floating-bar {
  position: absolute;
  z-index: 15;
  background: rgba(20, 22, 26, 0.95);
  border: 1px solid var(--amarillo);
  border-radius: 8px;
  padding: 4px;
  display: flex;
  gap: 4px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.6);
  transform: translate(-50%, -100%);
  pointer-events: auto;
}

.floating-bar button {
  background: #272B31;
  color: var(--blanco);
  border: 1px solid #3C424B;
  border-radius: 5px;
  padding: 4px 7px;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}
.floating-bar button:hover { border-color: var(--amarillo); color: var(--amarillo); }
.floating-bar button.danger:hover { border-color: var(--rojo); color: #FCA5A5; }

/* Right Inspector */
.inspector-empty {
  padding: 14px;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.5;
}
.inspector-empty ul { padding-left: 16px; margin: 8px 0 12px; }
.inspector-empty li { margin-bottom: 6px; }
.tip-box {
  background: var(--gris-panel);
  border-left: 3px solid var(--amarillo);
  padding: 8px 10px;
  border-radius: 5px;
  font-size: 11.5px;
}
.tip-box code {
  background: #141619;
  padding: 1px 4px;
  border-radius: 3px;
  color: var(--amarillo);
}

.inspector-content {
  padding: 12px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.insp-title-row { display: flex; flex-direction: column; gap: 4px; }
.insp-badge {
  align-self: flex-start;
  font-size: 10px;
  font-weight: 800;
  text-transform: uppercase;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--amarillo);
  color: #111;
}
.insp-title-row h3 { margin: 0; font-size: 14px; color: var(--blanco); }
.insp-meta { font-size: 11.5px; color: var(--muted); }

.insp-alerts { display: flex; flex-direction: column; gap: 6px; }
.alert-item {
  font-size: 11.5px;
  padding: 7px 9px;
  border-radius: 6px;
  line-height: 1.35;
  font-weight: 600;
}
.alert-warn { background: rgba(245, 158, 11, 0.16); border: 1px solid #F59E0B; color: #FDE68A; }
.alert-error { background: rgba(214, 40, 40, 0.18); border: 1px solid var(--rojo); color: #FECACA; }
.alert-ok { background: rgba(34, 197, 94, 0.16); border: 1px solid #22C55E; color: #BBF7D0; }

.insp-section {
  background: var(--gris-panel);
  border: 1px solid var(--gris-border);
  border-radius: 7px;
  padding: 9px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.insp-section-title {
  font-size: 10.5px;
  text-transform: uppercase;
  font-weight: 800;
  color: var(--muted);
  letter-spacing: 0.5px;
}
.coord-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.coord-grid label { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--muted); }
.coord-grid input { font-weight: 700; font-size: 13px; }
.coord-mm-readout { font-size: 10.5px; color: var(--muted); font-variant-numeric: tabular-nums; }

.rot-quick-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
.rot-fine-row { display: flex; align-items: center; gap: 6px; }
.rot-fine-row input[type="range"] { flex: 1; accent-color: var(--amarillo); }
.rot-num-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.inline-num { display: flex; align-items: center; gap: 6px; font-size: 11px; color: var(--muted); }
.inline-num input { width: 64px; font-weight: 700; text-align: center; }

.insp-actions { display: flex; flex-direction: column; gap: 6px; }

/* Modals */
.modal {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.75);
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.modal-card {
  background: #1B1E23;
  border: 1px solid var(--gris-border);
  border-top: 4px solid var(--amarillo);
  border-radius: 10px;
  width: 100%;
  max-width: 620px;
  max-height: 88vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.modal-wide { max-width: 960px; }

.modal-head {
  padding: 14px 18px;
  border-bottom: 1px solid var(--gris-border);
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.modal-head h2 { margin: 0 0 3px; font-size: 17px; color: var(--blanco); }
.modal-head p { margin: 0; font-size: 12px; color: var(--muted); }
.modal-head-actions { display: flex; gap: 8px; }

.modal-body {
  padding: 16px 18px;
  overflow-y: auto;
}

.share-url-row { display: flex; gap: 8px; margin-bottom: 12px; }
.share-url-row input { flex: 1; font-family: Menlo, monospace; font-size: 11.5px; }
.share-summary {
  background: var(--gris-panel);
  border: 1px solid var(--gris-border);
  border-radius: 7px;
  padding: 10px 12px;
  font-size: 12.5px;
  line-height: 1.5;
  margin-bottom: 14px;
}
.share-cta-row { display: flex; justify-content: flex-end; }

/* Dimensions Sheet Table */
.dim-panel-block { margin-bottom: 18px; }
.dim-panel-title {
  background: var(--gris-gu);
  border-left: 4px solid var(--amarillo);
  padding: 6px 10px;
  font-size: 13px;
  font-weight: 800;
  color: var(--blanco);
  margin-bottom: 8px;
  border-radius: 4px;
}

.dim-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.dim-table th, .dim-table td {
  padding: 6px 8px;
  border-bottom: 1px solid var(--gris-border);
  text-align: left;
}
.dim-table th { color: var(--muted); font-size: 11px; text-transform: uppercase; }
.dim-table td.num { text-align: right; font-variant-numeric: tabular-nums; font-weight: 700; }

.toast {
  position: fixed;
  bottom: 18px;
  left: 50%;
  transform: translateX(-50%);
  background: var(--amarillo);
  color: #111;
  font-weight: 800;
  font-size: 13px;
  padding: 9px 16px;
  border-radius: 999px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.5);
  z-index: 80;
}

/* Responsive Tablet & Mobile */
@media (max-width: 1080px) {
  html, body { overflow: auto; height: auto; }
  .workspace {
    grid-template-columns: 1fr;
    height: auto;
  }
  .sidebar { max-height: 310px; border-right: none; border-bottom: 1px solid var(--gris-border); }
  .stage-wrap { min-height: 460px; }
  .inspector { border-left: none; border-top: 1px solid var(--gris-border); }
}

/* Crisp Print Mode for Mounting Dimensions Sheet */
@media print {
  body { background: #fff; color: #111; overflow: visible; }
  .topbar, .workspace, .toast, #shareModal { display: none !important; }
  #dimensionsModal {
    position: static;
    display: block !important;
    background: #fff;
    padding: 0;
  }
  .modal-card {
    border: none;
    max-width: none;
    max-height: none;
    background: #fff;
    color: #111;
  }
  .modal-head-actions { display: none !important; }
  .modal-head h2, .modal-head p { color: #111; }
  .dim-panel-title { background: #eee; color: #111; border-left-color: #111; }
  .dim-table th, .dim-table td { color: #111; border-color: #ccc; }
}
"""


def _build_app_js() -> str:
    return r"""/* Configurador Interactivo 1:1 — EL TALLER DE CARLOS
 * Static zero-backend app powered by window.TALLER_CATALOG.
 * Supports Pointer Events (mouse + touch), exact rotated bounding boxes,
 * live rotation handle, real-time screw/gap alerts, modular label splitting,
 * custom tool sketches, WhatsApp URL-hash sharing, and PNG/Print export.
 */
(function () {
  "use strict";

  const CATALOG = window.TALLER_CATALOG;
  if (!CATALOG) {
    console.error("TALLER_CATALOG no se cargó.");
    return;
  }

  const SVG_NS = "http://www.w3.org/2000/svg";
  const STORAGE_KEY = "taller_carlos_state_v2";
  const LEGACY_STORAGE_KEY = "taller_carlos_design_v1";
  const PANELS = CATALOG.panels;
  const PANEL_W = PANELS.width_mm;
  const PANEL_H = PANELS.height_mm;
  const GAP = PANELS.gap_between_panels_mm;
  const TOTAL_W = PANELS.total_width_mm;
  const INSET_X = PANELS.wall_holes.inset_x_mm;
  const INSET_Y = PANELS.wall_holes.inset_y_mm;
  const CAP_R = PANELS.wall_holes.screw_cap_diameter_mm / 2.0;

  // Lookup maps
  const vinylMap = new Map(CATALOG.vinyl_items.map((it) => [it.id, it]));
  const sublabelMap = new Map(CATALOG.sublabel_items.map((it) => [it.id, it]));
  const hardwareMap = new Map(CATALOG.hardware_items.map((it) => [it.id, it]));

  // All 16 corner wall-screw centers in global 1618 x 800 mm coordinates
  const SCREW_CENTERS = [];
  PANELS.definitions.forEach((p) => {
    const ox = p.offset_x_mm;
    SCREW_CENTERS.push(
      { panelId: p.id, panelNum: p.number, x: ox + INSET_X, y: INSET_Y, top: true },
      { panelId: p.id, panelNum: p.number, x: ox + PANEL_W - INSET_X, y: INSET_Y, top: true },
      { panelId: p.id, panelNum: p.number, x: ox + INSET_X, y: PANEL_H - INSET_Y, top: false },
      { panelId: p.id, panelNum: p.number, x: ox + PANEL_W - INSET_X, y: PANEL_H - INSET_Y, top: false }
    );
  });

  // Application state
  let state = {
    headerPanelId: CATALOG.header_default_panel_id || "panel_2",
    items: [], // { uid, def_id, kind: 'vinyl'|'sublabel'|'hardware'|'custom', cx, cy, angle, flipX }
    customDefs: [], // { id, name, width_mm, height_mm, shape, color }
  };

  let ui = {
    selectedUid: null,
    activeTab: "tools",
    gridMm: 10,
    snapMm: 0,
    showClearance: true,
    xrayMode: false,
    zoom: 1.0,
    undoStack: [],
    redoStack: [],
  };

  let interaction = null; // active canvas drag or rotate session
  let catalogDrag = null; // active sidebar-to-canvas drag-and-drop session

  // DOM references
  const svgEl = document.getElementById("plannerSvg");
  const canvasViewport = document.getElementById("canvasViewport");
  const canvasInner = document.getElementById("canvasInner");
  const floatingBar = document.getElementById("floatingBar");
  const fbSplitBtn = document.getElementById("fbSplitBtn");
  const catalogList = document.getElementById("catalogList");
  const catalogDragHint = document.getElementById("catalogDragHint");
  const dragGhost = document.getElementById("dragGhost");
  const customForm = document.getElementById("customToolForm");
  const customSavedList = document.getElementById("customSavedList");
  const placedCounter = document.getElementById("placedCounter");
  const globalAlertsBadge = document.getElementById("globalAlertsBadge");
  const saveStatusBadge = document.getElementById("saveStatusBadge");
  const headerPanelSelect = document.getElementById("headerPanelSelect");
  const gridSelect = document.getElementById("gridSelect");
  const btnClearance = document.getElementById("btnClearance");
  const btnXray = document.getElementById("btnXray");
  const btnUndo = document.getElementById("btnUndo");
  const btnRedo = document.getElementById("btnRedo");

  // Inspector DOM
  const inspEmpty = document.getElementById("inspectorEmpty");
  const inspContent = document.getElementById("inspectorContent");
  const inspBadge = document.getElementById("inspBadge");
  const inspName = document.getElementById("inspName");
  const inspPanelInfo = document.getElementById("inspPanelInfo");
  const inspAlerts = document.getElementById("inspAlerts");
  const inspX = document.getElementById("inspX");
  const inspY = document.getElementById("inspY");
  const inspMmReadout = document.getElementById("inspMmReadout");
  const inspAngleRange = document.getElementById("inspAngleRange");
  const inspAngleNum = document.getElementById("inspAngleNum");
  const inspSplitBtn = document.getElementById("inspSplitBtn");
  const inspDuplicateBtn = document.getElementById("inspDuplicateBtn");
  const inspRemoveBtn = document.getElementById("inspRemoveBtn");

  // ---------- Geometry & Catalog Helpers ----------

  function cloneState(s) {
    return JSON.parse(JSON.stringify(s));
  }

  function getCustomDef(id) {
    return state.customDefs.find((c) => c.id === id) || null;
  }

  function getDefinition(item) {
    if (item.kind === "vinyl") return vinylMap.get(item.def_id) || null;
    if (item.kind === "sublabel") return sublabelMap.get(item.def_id) || null;
    if (item.kind === "hardware") return hardwareMap.get(item.def_id) || null;
    if (item.kind === "custom") return getCustomDef(item.def_id);
    return null;
  }

  function normalizeAngle(deg) {
    const a = Math.round(deg) % 360;
    return a < 0 ? a + 360 : a;
  }

  function getRotatedMetrics(cx, cy, w, h, angleDeg) {
    const rad = ((angleDeg || 0) * Math.PI) / 180;
    const c = Math.abs(Math.cos(rad));
    const s = Math.abs(Math.sin(rad));
    const rotW = w * c + h * s;
    const rotH = w * s + h * c;
    const left = cx - rotW / 2;
    const top = cy - rotH / 2;
    return { left, top, right: left + rotW, bottom: top + rotH, rotW, rotH };
  }

  function getPanelForX(cx) {
    let best = PANELS.definitions[0];
    let bestDist = Infinity;
    for (const p of PANELS.definitions) {
      const center = p.offset_x_mm + PANEL_W / 2;
      const d = Math.abs(cx - center);
      if (d < bestDist) {
        bestDist = d;
        best = p;
      }
    }
    return best;
  }

  function pointToRectDist(px, py, r) {
    const dx = Math.max(r.left - px, 0, px - r.right);
    const dy = Math.max(r.top - py, 0, py - r.bottom);
    return Math.hypot(dx, dy);
  }

  function evaluateItemAlerts(item) {
    const def = getDefinition(item);
    if (!def) return [];
    const m = getRotatedMetrics(item.cx, item.cy, def.width_mm, def.height_mm, item.angle);
    const panel = getPanelForX(item.cx);
    const pLeft = panel.offset_x_mm;
    const pRight = pLeft + PANEL_W;
    const alerts = [];

    // 1. Crosses 10 mm gap between boards?
    for (let i = 0; i < PANELS.definitions.length - 1; i++) {
      const gStart = PANELS.definitions[i].offset_x_mm + PANEL_W;
      const gEnd = gStart + GAP;
      if (m.left < gEnd - 0.2 && m.right > gStart + 0.2) {
        alerts.push({
          level: "error",
          text: `Cruza la junta de 10 mm entre Panel ${i + 1} y Panel ${i + 2}.`,
        });
      }
    }

    // 2. Exceeds board boundaries?
    if (
      m.left < pLeft - 0.5 ||
      m.right > pRight + 0.5 ||
      m.top < -0.5 ||
      m.bottom > PANEL_H + 0.5
    ) {
      if (!alerts.length) {
        alerts.push({
          level: "error",
          text: `Sobresale fuera de los bordes de ${panel.name} (39,7 × 80 cm).`,
        });
      }
    }

    // 3. Corner screw cap interference (18 mm minimum radius from screw center)
    let hitsScrew = false;
    let yeabettTopBonus = false;
    const isYeabett = item.kind === "hardware" && def.hw_type === "yeabett_drill_holder";
    const angleFlat = normalizeAngle(item.angle) % 180 === 0;

    for (const sc of SCREW_CENTERS) {
      const d = pointToRectDist(sc.x, sc.y, m);
      if (d < 18.0) {
        if (isYeabett && sc.top && angleFlat && m.top >= 4 && m.top <= 26 && sc.panelId === panel.id) {
          yeabettTopBonus = true;
        } else {
          hitsScrew = true;
        }
      }
    }

    if (yeabettTopBonus) {
      alerts.push({
        level: "ok",
        text: "Opción A recomendada: los 2 colisos exteriores (35–36 cm) aprovechan los tirafondos largos de pared (Bolsa A) + 2 pasantes centrales (Bolsa C).",
      });
    }
    if (hitsScrew) {
      alerts.push({
        level: "warn",
        text: "Pisa un tapatornillos de esquina (Ø 14 mm a 3 cm de los bordes).",
      });
    }
    return alerts;
  }

  function buildCustomSvgInner(def) {
    const w = def.width_mm;
    const h = def.height_mm;
    const col = def.color || "#F4B41A";
    const label = escapeXml(def.name.slice(0, 18).toUpperCase());
    const fs = Math.max(7.5, Math.min(13, Math.min(w, h) * 0.22));
    if (def.shape === "vertical") {
      const r = Math.min(10, w * 0.3);
      return (
        `<rect x="1.5" y="1.5" width="${(w - 3).toFixed(1)}" height="${(h - 3).toFixed(1)}" rx="${r.toFixed(1)}" fill="${col}" fill-opacity="0.88" stroke="#111315" stroke-width="1.2" stroke-dasharray="6 3"/>` +
        `<text x="${(w / 2).toFixed(1)}" y="${(h / 2 + fs * 0.35).toFixed(1)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="${fs.toFixed(1)}" fill="#16181A" text-anchor="middle">${label}</text>`
      );
    }
    if (def.shape === "horizontal") {
      const r = Math.min(10, h * 0.35);
      return (
        `<rect x="1.5" y="1.5" width="${(w - 3).toFixed(1)}" height="${(h - 3).toFixed(1)}" rx="${r.toFixed(1)}" fill="${col}" fill-opacity="0.88" stroke="#111315" stroke-width="1.2" stroke-dasharray="6 3"/>` +
        `<text x="${(w / 2).toFixed(1)}" y="${(h / 2 + fs * 0.35).toFixed(1)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="${fs.toFixed(1)}" fill="#16181A" text-anchor="middle">${label}</text>`
      );
    }
    return (
      `<rect x="1.5" y="1.5" width="${(w - 3).toFixed(1)}" height="${(h - 3).toFixed(1)}" rx="3" fill="${col}" fill-opacity="0.84" stroke="#111315" stroke-width="1.2" stroke-dasharray="5 3"/>` +
      `<text x="${(w / 2).toFixed(1)}" y="${(h / 2 + fs * 0.35).toFixed(1)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="${fs.toFixed(1)}" fill="#16181A" text-anchor="middle">${label}</text>`
    );
  }

  function escapeXml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtCm(mm) {
    return (mm / 10).toFixed(1).replace(".", ",");
  }

  // ---------- History & Persistence ----------

  function pushUndo() {
    ui.undoStack.push(cloneState(state));
    if (ui.undoStack.length > 50) ui.undoStack.shift();
    ui.redoStack = [];
    updateUndoButtons();
  }

  function undo() {
    if (!ui.undoStack.length) return;
    ui.redoStack.push(cloneState(state));
    state = ui.undoStack.pop();
    ui.selectedUid = null;
    saveLocal();
    renderAll();
  }

  function redo() {
    if (!ui.redoStack.length) return;
    ui.undoStack.push(cloneState(state));
    state = ui.redoStack.pop();
    ui.selectedUid = null;
    saveLocal();
    renderAll();
  }

  function updateUndoButtons() {
    btnUndo.disabled = ui.undoStack.length === 0;
    btnRedo.disabled = ui.redoStack.length === 0;
  }

  let saveBadgeTimer = null;
  function saveLocal() {
    try {
      const bundle = {
        headerPanelId: state.headerPanelId,
        items: state.items,
        customDefs: state.customDefs,
        uiPrefs: {
          gridMm: ui.gridMm,
          showClearance: ui.showClearance,
          xrayMode: ui.xrayMode,
          activeTab: ui.activeTab,
        },
        savedAt: Date.now(),
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(bundle));
      if (saveStatusBadge) {
        saveStatusBadge.textContent = "✓ Guardado en navegador";
        saveStatusBadge.classList.add("just-saved");
        clearTimeout(saveBadgeTimer);
        saveBadgeTimer = setTimeout(() => saveStatusBadge.classList.remove("just-saved"), 1100);
      }
    } catch (_e) {
      // Ignore private-mode storage restrictions
    }
  }

  function encodeDesignHash(s) {
    const payload = {
      h: s.headerPanelId,
      i: s.items.map((it) => [
        it.uid,
        it.def_id,
        it.kind[0], // v, s, h, c
        Math.round(it.cx * 10) / 10,
        Math.round(it.cy * 10) / 10,
        normalizeAngle(it.angle || 0),
        it.flipX ? 1 : 0,
      ]),
      c: s.customDefs.map((cd) => [cd.id, cd.name, cd.width_mm, cd.height_mm, cd.shape, cd.color]),
    };
    const json = JSON.stringify(payload);
    const bytes = new TextEncoder().encode(json);
    let bin = "";
    bytes.forEach((b) => {
      bin += String.fromCharCode(b);
    });
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  function decodeDesignHash(hashStr) {
    try {
      const clean = hashStr.replace(/^#?design=/, "");
      if (!clean) return null;
      let b64 = clean.replace(/-/g, "+").replace(/_/g, "/");
      while (b64.length % 4) b64 += "=";
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const payload = JSON.parse(new TextDecoder().decode(bytes));
      const kindMap = { v: "vinyl", s: "sublabel", h: "hardware", c: "custom" };
      const customDefs = (payload.c || []).map((arr) => ({
        id: arr[0],
        name: arr[1],
        width_mm: Number(arr[2]),
        height_mm: Number(arr[3]),
        shape: arr[4] || "rect",
        color: arr[5] || "#F4B41A",
      }));
      const items = (payload.i || []).map((arr) => ({
        uid: arr[0],
        def_id: arr[1],
        kind: kindMap[arr[2]] || "vinyl",
        cx: Number(arr[3]),
        cy: Number(arr[4]),
        angle: normalizeAngle(Number(arr[5]) || 0),
        flipX: Boolean(arr[6]),
      }));
      return {
        headerPanelId: payload.h || "panel_2",
        items,
        customDefs,
      };
    } catch (err) {
      console.warn("No se pudo decodificar #design=", err);
      return null;
    }
  }

  function loadInitialState() {
    if (window.location.hash && window.location.hash.startsWith("#design=")) {
      const fromHash = decodeDesignHash(window.location.hash);
      if (fromHash && fromHash.items.length) {
        state = fromHash;
        saveLocal();
        try {
          window.history.replaceState(null, "", window.location.pathname + window.location.search);
        } catch (_e) {
          // ignore on file://
        }
        showToast("Diseño cargado y guardado en tu navegador");
        return;
      }
    }
    try {
      const raw = localStorage.getItem(STORAGE_KEY) || localStorage.getItem(LEGACY_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.items)) {
          state = {
            headerPanelId: parsed.headerPanelId || CATALOG.header_default_panel_id || "panel_2",
            items: parsed.items,
            customDefs: Array.isArray(parsed.customDefs) ? parsed.customDefs : [],
          };
          if (parsed.uiPrefs && typeof parsed.uiPrefs === "object") {
            if (typeof parsed.uiPrefs.gridMm === "number") {
              ui.gridMm = parsed.uiPrefs.gridMm;
              gridSelect.value = String(ui.gridMm);
            }
            if (typeof parsed.uiPrefs.showClearance === "boolean") {
              ui.showClearance = parsed.uiPrefs.showClearance;
              btnClearance.classList.toggle("active", ui.showClearance);
            }
            if (typeof parsed.uiPrefs.xrayMode === "boolean") {
              ui.xrayMode = parsed.uiPrefs.xrayMode;
              btnXray.classList.toggle("active", ui.xrayMode);
            }
            if (["tools", "hardware", "custom"].includes(parsed.uiPrefs.activeTab)) {
              ui.activeTab = parsed.uiPrefs.activeTab;
              document.querySelectorAll(".tab").forEach((t) => {
                t.classList.toggle("active", t.getAttribute("data-tab") === ui.activeTab);
              });
            }
          }
          return;
        }
      }
    } catch (_e) {
      // ignore
    }
    state = cloneState(CATALOG.default_layout);
    saveLocal();
  }

  // ---------- Header Board Relocation ----------

  function moveHeaderToPanel(newPanelId) {
    const target = PANELS.definitions.find((p) => p.id === newPanelId);
    if (!target) return;
    pushUndo();
    state.headerPanelId = newPanelId;
    for (const it of state.items) {
      const def = getDefinition(it);
      if (it.kind === "vinyl" && def && def.preinstalled) {
        it.cx = round1(target.offset_x_mm + def.default_x_mm + def.width_mm / 2);
        it.cy = round1(def.default_y_mm + def.height_mm / 2);
        it.angle = 0;
        it.flipX = false;
      }
    }
    saveLocal();
    renderAll();
  }

  function round1(v) {
    return Math.round(v * 10) / 10;
  }

  // ---------- Add / Remove / Split / Transform Items ----------

  function countPlacedByDef(defId) {
    return state.items.filter((it) => it.def_id === defId).length;
  }

  function placeItemAtSvgCoords(kind, defId, svgX, svgY) {
    let def = null;
    if (kind === "vinyl") def = vinylMap.get(defId);
    else if (kind === "sublabel") def = sublabelMap.get(defId);
    else if (kind === "hardware") def = hardwareMap.get(defId);
    else if (kind === "custom") def = getCustomDef(defId);
    if (!def) return false;

    if (kind === "hardware") {
      const maxQty = def.max_qty || 1;
      if (countPlacedByDef(defId) >= maxQty) {
        const existing = state.items.find((it) => it.def_id === defId);
        if (existing) {
          ui.selectedUid = existing.uid;
          renderAll();
        }
        showToast("Ya están colocadas todas las unidades de este soporte");
        return false;
      }
    }

    pushUndo();
    const uid = `${kind[0]}_${defId}_${Date.now().toString(36).slice(-4)}`;
    const clampedX = round1(Math.max(-20, Math.min(TOTAL_W + 20, svgX)));
    const clampedY = round1(Math.max(-20, Math.min(PANEL_H + 20, svgY)));
    const newItem = {
      uid,
      def_id: defId,
      kind,
      cx: clampedX,
      cy: clampedY,
      angle: 0,
      flipX: false,
    };
    state.items.push(newItem);
    ui.selectedUid = uid;
    saveLocal();
    renderAll();
    return true;
  }

  function deleteCustomDef(cid) {
    const def = getCustomDef(cid);
    if (!def) return;
    pushUndo();
    state.customDefs = state.customDefs.filter((c) => c.id !== cid);
    state.items = state.items.filter((it) => !(it.kind === "custom" && it.def_id === cid));
    if (ui.selectedUid && !state.items.some((it) => it.uid === ui.selectedUid)) {
      ui.selectedUid = null;
    }
    saveLocal();
    renderAll();
    showToast(`Herramienta «${def.name}» eliminada`);
  }

  function removeSelected() {
    if (!ui.selectedUid) return;
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) {
      showToast("El rótulo «EL TALLER DE CARLOS» va preinstalado; cámbialo de tablero con el selector Cabecera");
      return;
    }
    pushUndo();
    state.items = state.items.filter((x) => x.uid !== ui.selectedUid);
    ui.selectedUid = null;
    saveLocal();
    renderAll();
  }

  function splitSelectedModular() {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it || it.kind !== "vinyl") return;
    const def = vinylMap.get(it.def_id);
    if (!def || !def.split_ids || !def.split_ids.length) return;

    pushUndo();
    const rad = ((it.angle || 0) * Math.PI) / 180;
    const cosA = Math.cos(rad);
    const sinA = Math.sin(rad);
    const flip = it.flipX ? -1 : 1;

    const newSubs = [];
    def.split_ids.forEach((sid) => {
      const sdef = sublabelMap.get(sid);
      if (!sdef) return;
      const rx = sdef.rel_cx_mm * flip;
      const ry = sdef.rel_cy_mm;
      const ncx = it.cx + rx * cosA - ry * sinA;
      const ncy = it.cy + rx * sinA + ry * cosA;
      newSubs.push({
        uid: `s_${sid}_${Date.now().toString(36).slice(-4)}`,
        def_id: sid,
        kind: "sublabel",
        cx: round1(ncx),
        cy: round1(ncy),
        angle: it.angle || 0,
        flipX: Boolean(it.flipX),
      });
    });

    state.items = state.items.filter((x) => x.uid !== it.uid).concat(newSubs);
    ui.selectedUid = newSubs.length ? newSubs[0].uid : null;
    saveLocal();
    renderAll();
    showToast(`Separado en ${newSubs.length} etiquetas independientes`);
  }

  function rotateSelectedBy(deltaDeg) {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) return;
    pushUndo();
    it.angle = normalizeAngle((it.angle || 0) + deltaDeg);
    saveLocal();
    renderAll();
  }

  function setSelectedAngle(absDeg) {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) return;
    it.angle = normalizeAngle(absDeg);
    saveLocal();
    renderCanvasAndInspector();
  }

  function flipSelected() {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) return;
    pushUndo();
    it.flipX = !it.flipX;
    saveLocal();
    renderAll();
  }

  // ---------- Rendering SVG Workspace ----------

  function buildWorkspaceSvgMarkup(forExport) {
    const gridMm = forExport ? 0 : ui.gridMm;
    const parts = [];

    // Background mat
    parts.push(`<rect x="-50" y="-70" width="1718" height="930" rx="10" fill="${forExport ? "#EEF0F3" : "#16191D"}"/>`);

    // Outer total width & height dimension lines
    const dimCol = forExport ? "#374151" : "#9CA3AF";
    parts.push(
      `<line x1="0" y1="-34" x2="${TOTAL_W}" y2="-34" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="0" y1="-42" x2="0" y2="-26" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="${TOTAL_W}" y1="-42" x2="${TOTAL_W}" y2="-26" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<rect x="${TOTAL_W / 2 - 140}" y="-46" width="280" height="22" rx="4" fill="${forExport ? "#EEF0F3" : "#16191D"}"/>` +
      `<text x="${TOTAL_W / 2}" y="-30" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="16" fill="${forExport ? "#111827" : "#F4F4F0"}" text-anchor="middle">ANCHO TOTAL: 1618 mm (161,8 cm)</text>` +
      `<line x1="-26" y1="0" x2="-26" y2="${PANEL_H}" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="-34" y1="0" x2="-18" y2="0" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="-34" y1="${PANEL_H}" x2="-18" y2="${PANEL_H}" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<g transform="translate(-33, ${PANEL_H / 2}) rotate(-90)"><text x="0" y="0" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="14" fill="${dimCol}" text-anchor="middle">ALTO: 800 mm (80 cm)</text></g>`
    );

    // 4 Gris Gu melamine boards + optional grid + 16 corner screw caps
    PANELS.definitions.forEach((p, idx) => {
      const ox = p.offset_x_mm;
      parts.push(
        `<rect x="${ox}" y="0" width="${PANEL_W}" height="${PANEL_H}" rx="2" fill="${CATALOG.palette.melamine_gris_gu}" stroke="#111315" stroke-width="2.2"/>`
      );

      // Subtle millimeter grid
      if (gridMm > 0) {
        const lines = [];
        for (let gx = gridMm; gx < PANEL_W; gx += gridMm) {
          const major = gx % 50 === 0;
          lines.push(
            `<line x1="${ox + gx}" y1="0" x2="${ox + gx}" y2="${PANEL_H}" stroke="#FFFFFF" stroke-opacity="${major ? 0.1 : 0.04}" stroke-width="${major ? 0.9 : 0.5}"/>`
          );
        }
        for (let gy = gridMm; gy < PANEL_H; gy += gridMm) {
          const major = gy % 50 === 0;
          lines.push(
            `<line x1="${ox}" y1="${gy}" x2="${ox + PANEL_W}" y2="${gy}" stroke="#FFFFFF" stroke-opacity="${major ? 0.1 : 0.04}" stroke-width="${major ? 0.9 : 0.5}"/>`
          );
        }
        parts.push(`<g pointer-events="none">${lines.join("")}</g>`);
      }

      // Panel footer label
      parts.push(
        `<text x="${ox + PANEL_W / 2}" y="${PANEL_H + 26}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="15" fill="${forExport ? "#1F2937" : "#E5E7EB"}" text-anchor="middle">PANEL ${p.number} (39,7 × 80 cm)</text>`
      );

      // 10 mm gap marker between boards
      if (idx < PANELS.definitions.length - 1) {
        const gx = ox + PANEL_W + GAP / 2;
        parts.push(
          `<text x="${gx}" y="-8" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="11" fill="#D62828" text-anchor="middle">10</text>`
        );
      }
    });

    // 16 Corner wall-screw caps (Ø 14 mm)
    SCREW_CENTERS.forEach((sc) => {
      parts.push(
        `<g pointer-events="none">` +
        `<circle cx="${sc.x}" cy="${sc.y}" r="${CAP_R}" fill="#1F2225" stroke="#6B7280" stroke-width="1.2"/>` +
        `<circle cx="${sc.x}" cy="${sc.y}" r="2.2" fill="#4B5563"/>` +
        `</g>`
      );
    });

    // Clearance envelopes (drills & screwdrivers) under hardware
    if (ui.showClearance) {
      const clrParts = [];
      state.items.forEach((it) => {
        if (it.kind !== "hardware") return;
        const def = getDefinition(it);
        if (!def || !def.clearance) return;
        const cl = def.clearance;
        const tx = `translate(${it.cx}, ${it.cy}) rotate(${it.angle || 0}) translate(${-def.width_mm / 2}, ${-def.height_mm / 2})`;
        if (cl.below_mm) {
          clrParts.push(
            `<g transform="${tx}" pointer-events="none">` +
            `<rect x="6" y="${def.height_mm}" width="${def.width_mm - 12}" height="${cl.below_mm}" rx="5" fill="#F4B41A" fill-opacity="0.06" stroke="#F4B41A" stroke-opacity="0.45" stroke-width="1.3" stroke-dasharray="7 5"/>` +
            `<text x="${def.width_mm / 2}" y="${def.height_mm + cl.below_mm / 2}" font-family="Helvetica Neue, sans-serif" font-size="11" fill="#FDE68A" fill-opacity="0.75" text-anchor="middle">${escapeXml(cl.label || "")}</text>` +
            `</g>`
          );
        }
        if (cl.above_mm) {
          clrParts.push(
            `<g transform="${tx}" pointer-events="none">` +
            `<rect x="6" y="${-cl.above_mm}" width="${def.width_mm - 12}" height="${cl.above_mm}" rx="5" fill="#F4B41A" fill-opacity="0.06" stroke="#F4B41A" stroke-opacity="0.45" stroke-width="1.3" stroke-dasharray="7 5"/>` +
            `</g>`
          );
        }
      });
      parts.push(`<g id="clearanceLayer">${clrParts.join("")}</g>`);
    }

    // Render vinyls & custom sketches first, then physical hardware, then front-of-plastic overlays (MoKo Zones 2 & 3)
    const vinylLayer = [];
    const hardwareLayer = [];
    const overlayVinylLayer = [];

    state.items.forEach((it) => {
      const def = getDefinition(it);
      if (!def) return;
      const w = def.width_mm;
      const h = def.height_mm;
      const isPre = it.kind === "vinyl" && def.preinstalled;
      const alerts = evaluateItemAlerts(it);
      const hasErr = alerts.some((a) => a.level === "error");
      const hasWarn = alerts.some((a) => a.level === "warn");

      const fx = it.flipX ? -1 : 1;
      const tx = `translate(${it.cx}, ${it.cy}) rotate(${it.angle || 0}) scale(${fx}, 1) translate(${-w / 2}, ${-h / 2})`;

      let halo = "";
      if (!forExport && (hasErr || hasWarn)) {
        const hcol = hasErr ? "#EF4444" : "#F59E0B";
        halo = `<rect x="-3" y="-3" width="${w + 6}" height="${h + 6}" rx="4" fill="${hcol}" fill-opacity="0.14" stroke="${hcol}" stroke-width="2" stroke-dasharray="6 4"/>`;
      }

      if (it.kind === "vinyl" && def.svg_overlay_inner) {
        // MoKo 3-zone kit: Zone 1 (wood topper) sits behind MoKo box; Zones 2 & 3 sit visibly ON TOP of plastic!
        vinylLayer.push(
          `<g class="item-group" data-uid="${escapeXml(it.uid)}" transform="${tx}">` +
          `<rect x="0" y="0" width="${w}" height="${h}" fill="transparent"/>` +
          halo +
          def.svg_base_inner +
          `</g>`
        );
        overlayVinylLayer.push(
          `<g class="item-group" data-uid="${escapeXml(it.uid)}" transform="${tx}">` +
          def.svg_overlay_inner +
          `</g>`
        );
        return;
      }

      const inner = it.kind === "custom" ? buildCustomSvgInner(def) : def.svg_inner;
      const grp =
        `<g class="item-group ${isPre ? "preinstalled-item" : ""}" data-uid="${escapeXml(it.uid)}" transform="${tx}">` +
        `<rect x="0" y="0" width="${w}" height="${h}" fill="transparent"/>` +
        halo +
        inner +
        `</g>`;

      if (it.kind === "hardware") hardwareLayer.push(grp);
      else if (it.kind === "sublabel" && def.overlay_hardware) overlayVinylLayer.push(grp);
      else vinylLayer.push(grp);
    });

    parts.push(`<g id="vinylLayer">${vinylLayer.join("")}</g>`);
    parts.push(`<g id="hardwareLayer" class="hardware-layer-group">${hardwareLayer.join("")}</g>`);
    parts.push(`<g id="overlayVinylLayer">${overlayVinylLayer.join("")}</g>`);

    // Selection overlay & interactive circular rotation handle (never in PNG export)
    if (!forExport && ui.selectedUid) {
      const sel = state.items.find((x) => x.uid === ui.selectedUid);
      const def = sel ? getDefinition(sel) : null;
      if (sel && def) {
        const w = def.width_mm;
        const h = def.height_mm;
        const isPre = sel.kind === "vinyl" && def.preinstalled;
        const m = getRotatedMetrics(sel.cx, sel.cy, w, h, sel.angle);
        const tx = `translate(${sel.cx}, ${sel.cy}) rotate(${sel.angle || 0}) translate(${-w / 2}, ${-h / 2})`;
        const stemLen = 28;
        const handleY = -stemLen;

        parts.push(
          `<g id="selectionOverlay">` +
          // Rotated outer AABB hint (shows exact panel margins)
          `<rect x="${m.left}" y="${m.top}" width="${m.rotW}" height="${m.rotH}" fill="none" stroke="#60A5FA" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="4 4" pointer-events="none"/>` +
          // Tight item frame + rotation handle attached at top-center of piece
          `<g transform="${tx}">` +
          `<rect x="-2" y="-2" width="${w + 4}" height="${h + 4}" rx="3" fill="none" stroke="#F4B41A" stroke-width="2.2" pointer-events="none"/>` +
          (isPre
            ? ""
            : `<line x1="${w / 2}" y1="-2" x2="${w / 2}" y2="${handleY + 11}" stroke="#F4B41A" stroke-width="2" pointer-events="none"/>` +
              `<g class="rot-handle" data-rot-uid="${escapeXml(sel.uid)}" transform="translate(${w / 2}, ${handleY})">` +
              `<circle cx="0" cy="0" r="13" fill="#F4B41A" stroke="#111315" stroke-width="2"/>` +
              `<text x="0" y="5" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="16" fill="#111315" text-anchor="middle" pointer-events="none">⟳</text>` +
              `</g>`) +
          `</g>` +
          // Live angle pill when rotated
          (sel.angle
            ? `<g transform="translate(${sel.cx}, ${m.bottom + 18})" pointer-events="none">` +
              `<rect x="-22" y="-10" width="44" height="18" rx="4" fill="#111315" stroke="#F4B41A" stroke-width="1.2"/>` +
              `<text x="0" y="3" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="11" fill="#F4B41A" text-anchor="middle">${sel.angle}°</text>` +
              `</g>`
            : "") +
          `</g>`
        );
      }
    }

    return parts.join("");
  }

  function renderCanvasAndInspector() {
    svgEl.innerHTML = buildWorkspaceSvgMarkup(false);
    svgEl.classList.toggle("xray-mode", ui.xrayMode);
    applyZoom();
    updateFloatingBar();
    renderInspector();
    updateGlobalAlerts();
    updateUndoButtons();
    headerPanelSelect.value = state.headerPanelId;
    placedCounter.textContent = `${state.items.length} colocadas`;
  }

  function renderAll() {
    renderCanvasAndInspector();
    renderCatalog();
  }

  function applyZoom() {
    const vpW = Math.max(320, canvasViewport.clientWidth - 36);
    const vpH = Math.max(260, canvasViewport.clientHeight - 36);
    const baseFit = Math.min(vpW / 1718, vpH / 930);
    const pxW = Math.round(1718 * baseFit * ui.zoom);
    const pxH = Math.round(930 * baseFit * ui.zoom);
    svgEl.style.width = `${pxW}px`;
    svgEl.style.height = `${pxH}px`;
  }

  function updateFloatingBar() {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    const def = sel ? getDefinition(sel) : null;
    if (!sel || !def || (sel.kind === "vinyl" && def.preinstalled)) {
      floatingBar.classList.add("hidden");
      return;
    }

    const m = getRotatedMetrics(sel.cx, sel.cy, def.width_mm, def.height_mm, sel.angle);
    const svgW = parseFloat(svgEl.style.width) || svgEl.clientWidth;
    const svgH = parseFloat(svgEl.style.height) || svgEl.clientHeight;
    const sx = svgW / 1718;
    const sy = svgH / 930;

    const pxX = (sel.cx + 50) * sx;
    const pxY = Math.max(34, (m.top + 70) * sy - 38);

    floatingBar.style.left = `${pxX}px`;
    floatingBar.style.top = `${pxY}px`;
    const canSplit = sel.kind === "vinyl" && def.split_ids && def.split_ids.length > 0;
    fbSplitBtn.classList.toggle("hidden", !canSplit);
    floatingBar.classList.remove("hidden");
  }

  function renderInspector() {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    const def = sel ? getDefinition(sel) : null;
    if (!sel || !def) {
      inspEmpty.classList.remove("hidden");
      inspContent.classList.add("hidden");
      return;
    }

    inspEmpty.classList.add("hidden");
    inspContent.classList.remove("hidden");

    const isPre = sel.kind === "vinyl" && def.preinstalled;
    const m = getRotatedMetrics(sel.cx, sel.cy, def.width_mm, def.height_mm, sel.angle);
    const panel = getPanelForX(sel.cx);
    const localX = m.left - panel.offset_x_mm;
    const localY = m.top;

    inspBadge.textContent =
      sel.kind === "hardware"
        ? "Soporte"
        : sel.kind === "custom"
        ? "Herramienta Propia"
        : isPre
        ? "Cabecera Instalada"
        : sel.kind === "sublabel"
        ? "Etiqueta Suelta"
        : "Herramienta";
    inspName.textContent = def.name;
    inspPanelInfo.textContent = `${panel.name} · ${fmtCm(def.width_mm)} × ${fmtCm(def.height_mm)} cm`;

    inspX.value = (localX / 10).toFixed(1);
    inspY.value = (localY / 10).toFixed(1);
    inspX.disabled = isPre;
    inspY.disabled = isPre;
    inspMmReadout.textContent = `X: ${Math.round(localX)} mm · Y: ${Math.round(localY)} mm · Envolvente: ${Math.round(m.rotW)} × ${Math.round(m.rotH)} mm`;

    const ang = normalizeAngle(sel.angle || 0);
    inspAngleRange.value = String(ang);
    inspAngleNum.value = String(ang);
    inspAngleRange.disabled = isPre;
    inspAngleNum.disabled = isPre;

    // Alerts
    const alerts = evaluateItemAlerts(sel);
    inspAlerts.innerHTML = alerts
      .map((a) => `<div class="alert-item alert-${a.level}">${escapeXml(a.text)}</div>`)
      .join("");

    const canSplit = sel.kind === "vinyl" && def.split_ids && def.split_ids.length > 0;
    inspSplitBtn.classList.toggle("hidden", !canSplit);
    inspDuplicateBtn.classList.toggle("hidden", isPre || sel.kind === "hardware");
    inspRemoveBtn.classList.toggle("hidden", isPre);
  }

  function updateGlobalAlerts() {
    let warns = 0;
    let errs = 0;
    state.items.forEach((it) => {
      evaluateItemAlerts(it).forEach((a) => {
        if (a.level === "error") errs++;
        else if (a.level === "warn") warns++;
      });
    });
    if (errs + warns === 0) {
      globalAlertsBadge.textContent = "✓ Sin colisiones con tornillos ni juntas";
      globalAlertsBadge.className = "status-alerts all-ok";
    } else {
      globalAlertsBadge.textContent = `⚠ ${errs + warns} aviso(s) técnico(s) en el panel`;
      globalAlertsBadge.className = "status-alerts has-warn";
    }
  }

  // ---------- Catalog Sidebar Rendering ----------

  function renderCatalog() {
    const isCustomTab = ui.activeTab === "custom";
    catalogList.classList.toggle("hidden", isCustomTab);
    if (catalogDragHint) {
      catalogDragHint.classList.toggle("hidden", isCustomTab && state.customDefs.length === 0);
    }
    customForm.classList.toggle("hidden", !isCustomTab);

    if (isCustomTab) {
      renderCustomSavedList();
      return;
    }

    let entries = [];
    if (ui.activeTab === "hardware") {
      entries = CATALOG.hardware_items.map((hw) => ({ kind: "hardware", def: hw }));
    } else {
      // Unified "Herramientas" section: all vinyl silhouettes + any custom tools saved in browser
      entries = CATALOG.vinyl_items
        .filter((v) => !v.preinstalled)
        .map((v) => ({ kind: "vinyl", def: v }))
        .concat(state.customDefs.map((cd) => ({ kind: "custom", def: cd })));
    }

    catalogList.innerHTML = entries
      .map(({ kind, def }) => {
        const cnt = countPlacedByDef(def.id);
        const maxQty = kind === "hardware" ? def.max_qty || 1 : null;
        const isMaxed = maxQty !== null && cnt >= maxQty;
        const badges = [];
        if (kind === "hardware") {
          badges.push(`<span class="badge badge-hw">${cnt}/${maxQty} en panel</span>`);
        } else {
          if (def.is_new) badges.push('<span class="badge badge-new">¡NUEVA!</span>');
          if (kind === "custom") badges.push('<span class="badge badge-vale">Propia</span>');
          if (cnt > 0) badges.push(`<span class="badge badge-placed">En panel (${cnt})</span>`);
        }

        const innerMarkup = kind === "custom" ? buildCustomSvgInner(def) : def.svg_inner;
        const thumbSvg = `<svg viewBox="0 0 ${def.width_mm} ${def.height_mm}" xmlns="http://www.w3.org/2000/svg">${innerMarkup}</svg>`;
        const tipText = isMaxed
          ? "Ya está colocado en el panel (muévelo directamente allí)"
          : "Arrastra al panel para colocar";
        return (
          `<div class="cat-card ${cnt > 0 ? "is-placed" : ""} ${isMaxed ? "is-maxed" : ""}" data-drag-kind="${kind}" data-drag-id="${escapeXml(def.id)}" title="${tipText}">` +
          `<div class="cat-thumb">${thumbSvg}</div>` +
          `<div class="cat-info">` +
          `<div class="cat-name" title="${escapeXml(def.name)}">${escapeXml(def.name)}</div>` +
          `<div class="cat-dims">${fmtCm(def.width_mm)} × ${fmtCm(def.height_mm)} cm</div>` +
          `<div class="cat-badges">${badges.join("")}</div>` +
          `</div>` +
          `<div class="cat-grip" aria-hidden="true">⠿</div>` +
          `</div>`
        );
      })
      .join("");
  }

  function renderCustomSavedList() {
    if (!state.customDefs.length) {
      customSavedList.innerHTML = "";
      return;
    }
    customSavedList.innerHTML =
      `<div class="insp-section-title" style="margin-top:6px;">Tus herramientas guardadas (arrastra al panel)</div>` +
      state.customDefs
        .map((cd) => {
          const cnt = countPlacedByDef(cd.id);
          return (
            `<div class="cat-card ${cnt > 0 ? "is-placed" : ""}" data-drag-kind="custom" data-drag-id="${escapeXml(cd.id)}" title="Arrastra al panel para colocar">` +
            `<div class="cat-thumb"><svg viewBox="0 0 ${cd.width_mm} ${cd.height_mm}">${buildCustomSvgInner(cd)}</svg></div>` +
            `<div class="cat-info"><div class="cat-name">${escapeXml(cd.name)}</div>` +
            `<div class="cat-dims">${fmtCm(cd.width_mm)} × ${fmtCm(cd.height_mm)} cm</div>` +
            `<div class="cat-badges">` +
            (cnt > 0 ? `<span class="badge badge-placed">En panel (${cnt})</span>` : "") +
            `</div></div>` +
            `<button type="button" class="cat-del-btn" data-del-custom="${escapeXml(cd.id)}" title="Eliminar esta herramienta guardada">✕</button>` +
            `</div>`
          );
        })
        .join("");
  }

  // ---------- Pointer Events: Fluid Mouse + Touch Drag & Rotation ----------

  function clientToSvgPoint(clientX, clientY) {
    const pt = svgEl.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svgEl.getScreenCTM();
    return ctm ? pt.matrixTransform(ctm.inverse()) : { x: 0, y: 0 };
  }

  svgEl.addEventListener("pointerdown", (e) => {
    // Check rotation handle first
    const rotTarget = e.target.closest("[data-rot-uid]");
    if (rotTarget) {
      e.preventDefault();
      const uid = rotTarget.getAttribute("data-rot-uid");
      const item = state.items.find((x) => x.uid === uid);
      if (!item) return;
      pushUndo();
      svgEl.setPointerCapture(e.pointerId);
      interaction = {
        mode: "rotate",
        pointerId: e.pointerId,
        uid,
        cx: item.cx,
        cy: item.cy,
      };
      return;
    }

    const grp = e.target.closest(".item-group");
    if (!grp) {
      if (ui.selectedUid !== null) {
        ui.selectedUid = null;
        renderCanvasAndInspector();
      }
      return;
    }

    const uid = grp.getAttribute("data-uid");
    const item = state.items.find((x) => x.uid === uid);
    if (!item) return;
    const def = getDefinition(item);
    ui.selectedUid = uid;

    if (item.kind === "vinyl" && def && def.preinstalled) {
      renderCanvasAndInspector();
      return;
    }

    e.preventDefault();
    svgEl.setPointerCapture(e.pointerId);
    const pt = clientToSvgPoint(e.clientX, e.clientY);
    interaction = {
      mode: "drag",
      pointerId: e.pointerId,
      uid,
      offsetX: item.cx - pt.x,
      offsetY: item.cy - pt.y,
      moved: false,
    };
    renderCanvasAndInspector();
  });

  svgEl.addEventListener("pointermove", (e) => {
    if (!interaction || e.pointerId !== interaction.pointerId) return;
    const item = state.items.find((x) => x.uid === interaction.uid);
    const def = item ? getDefinition(item) : null;
    if (!item || !def) return;

    const pt = clientToSvgPoint(e.clientX, e.clientY);

    if (interaction.mode === "rotate") {
      // Angle where 0° is straight up (-90° in standard atan2); free continuous rotation (Shift snaps 15°)
      let deg = (Math.atan2(pt.y - interaction.cy, pt.x - interaction.cx) * 180) / Math.PI + 90;
      deg = normalizeAngle(deg);
      if (e.shiftKey) {
        deg = normalizeAngle(Math.round(deg / 15) * 15);
      }
      item.angle = deg;
      renderCanvasAndInspector();
      return;
    }

    if (interaction.mode === "drag") {
      if (!interaction.moved) {
        pushUndo();
        interaction.moved = true;
      }
      const ncx = pt.x + interaction.offsetX;
      const ncy = pt.y + interaction.offsetY;

      item.cx = round1(Math.max(-30, Math.min(TOTAL_W + 30, ncx)));
      item.cy = round1(Math.max(-30, Math.min(PANEL_H + 30, ncy)));
      renderCanvasAndInspector();
    }
  });

  function endInteraction(e) {
    if (!interaction || e.pointerId !== interaction.pointerId) return;
    try {
      svgEl.releasePointerCapture(e.pointerId);
    } catch (_err) {
      // ignore
    }
    interaction = null;
    saveLocal();
    renderCatalog();
  }

  svgEl.addEventListener("pointerup", endInteraction);
  svgEl.addEventListener("pointercancel", endInteraction);

  // ---------- Modals: Dimensions Sheet, Share Link, PNG Export ----------

  function openDimensionsModal() {
    const grouped = {};
    PANELS.definitions.forEach((p) => {
      grouped[p.id] = { panel: p, hardware: [], vinyls: [] };
    });

    state.items.forEach((it) => {
      const def = getDefinition(it);
      if (!def) return;
      const p = getPanelForX(it.cx);
      const m = getRotatedMetrics(it.cx, it.cy, def.width_mm, def.height_mm, it.angle);
      const row = {
        name: def.name,
        yMm: m.top,
        xCm: fmtCm(m.left - p.offset_x_mm),
        yCm: fmtCm(m.top),
        dimsCm: `${fmtCm(m.rotW)} × ${fmtCm(m.rotH)} cm`,
        angle: it.angle ? `${it.angle}°` : "0°",
        flip: it.flipX ? "Espejo" : "—",
        origin:
          it.kind === "hardware"
            ? "Soporte"
            : it.kind === "custom"
            ? "Herramienta propia"
            : def.preinstalled
            ? "Cabecera instalada"
            : "Herramienta",
      };
      if (it.kind === "hardware") grouped[p.id].hardware.push(row);
      else grouped[p.id].vinyls.push(row);
    });

    const html = PANELS.definitions
      .map((p) => {
        const g = grouped[p.id];
        const all = g.hardware
          .sort((a, b) => a.yMm - b.yMm)
          .concat(g.vinyls.sort((a, b) => a.yMm - b.yMm));
        if (!all.length) {
          return `<div class="dim-panel-block"><div class="dim-panel-title">${escapeXml(p.name)} — Sin elementos colocados</div></div>`;
        }
        const rows = all
          .map(
            (r) =>
              `<tr>` +
              `<td>${escapeXml(r.name)}</td>` +
              `<td>${escapeXml(r.origin)}</td>` +
              `<td class="num">${r.xCm} cm</td>` +
              `<td class="num">${r.yCm} cm</td>` +
              `<td class="num">${r.dimsCm}</td>` +
              `<td class="num">${r.angle}${r.flip !== "—" ? " · " + r.flip : ""}</td>` +
              `</tr>`
          )
          .join("");
        return (
          `<div class="dim-panel-block">` +
          `<div class="dim-panel-title">${escapeXml(p.name)} (39,7 × 80 cm)</div>` +
          `<table class="dim-table"><thead><tr>` +
          `<th>Elemento</th><th>Tipo</th><th style="text-align:right;">X izq.</th><th style="text-align:right;">Y sup.</th><th style="text-align:right;">Ocupación</th><th style="text-align:right;">Giro</th>` +
          `</tr></thead><tbody>${rows}</tbody></table></div>`
        );
      })
      .join("");

    document.getElementById("dimensionsBody").innerHTML = html;
    document.getElementById("dimensionsModal").classList.remove("hidden");
  }

  function openShareModal() {
    const hash = "#design=" + encodeDesignHash(state);
    const isFile = window.location.protocol === "file:";
    const baseUrl = isFile
      ? CATALOG.project.web_url.replace(/\/$/, "") + "/"
      : window.location.origin + window.location.pathname;
    const shareUrl = baseUrl + hash;

    const input = document.getElementById("shareUrlInput");
    input.value = shareUrl;

    let hwCount = 0;
    let toolCount = 0;
    const customUsed = [];
    state.items.forEach((it) => {
      const def = getDefinition(it);
      if (!def) return;
      if (it.kind === "hardware") {
        hwCount++;
      } else if (it.kind === "custom") {
        toolCount++;
        customUsed.push(`${def.name} (${fmtCm(def.width_mm)} × ${fmtCm(def.height_mm)} cm)`);
      } else if (!def.preinstalled) {
        toolCount++;
      }
    });

    const summaryLines = [
      `<strong>Resumen de tu diseño:</strong> ${hwCount} soporte(s) y ${toolCount} herramienta(s) colocadas · Cabecera en <strong>Panel ${state.headerPanelId.slice(-1)}</strong>.`,
    ];
    if (customUsed.length) {
      summaryLines.push(`<strong>Herramientas propias añadidas (${customUsed.length}):</strong> ${escapeXml(customUsed.join(", "))}.`);
    }
    document.getElementById("shareSummaryBox").innerHTML = summaryLines.join("<br/>");

    const waText = `¡Mira mi diseño para EL TALLER DE CARLOS! ${shareUrl}`;
    document.getElementById("btnWhatsAppShare").href =
      `https://wa.me/?text=${encodeURIComponent(waText)}`;

    document.getElementById("shareModal").classList.remove("hidden");

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(shareUrl).then(() => showToast("Enlace copiado al portapapeles")).catch(() => {});
    }
  }

  function exportDesignPng() {
    const cleanSvg =
      `<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1299" viewBox="-50 -70 1718 930">` +
      buildWorkspaceSvgMarkup(true) +
      `</svg>`;
    const blob = new Blob([cleanSvg], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = 2400;
      canvas.height = 1299;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#EEF0F3";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      const a = document.createElement("a");
      a.download = "mi_taller_de_carlos_1a1.png";
      a.href = canvas.toDataURL("image/png");
      a.click();
      showToast("Imagen PNG descargada");
    };
    img.src = url;
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  // ---------- Event Wiring ----------

  headerPanelSelect.addEventListener("change", () => moveHeaderToPanel(headerPanelSelect.value));
  gridSelect.addEventListener("change", () => {
    ui.gridMm = Number(gridSelect.value);
    saveLocal();
    renderCanvasAndInspector();
  });

  btnClearance.addEventListener("click", () => {
    ui.showClearance = !ui.showClearance;
    btnClearance.classList.toggle("active", ui.showClearance);
    saveLocal();
    renderCanvasAndInspector();
  });

  btnXray.addEventListener("click", () => {
    ui.xrayMode = !ui.xrayMode;
    btnXray.classList.toggle("active", ui.xrayMode);
    saveLocal();
    renderCanvasAndInspector();
  });

  btnUndo.addEventListener("click", undo);
  btnRedo.addEventListener("click", redo);

  document.getElementById("btnZoomIn").addEventListener("click", () => {
    ui.zoom = Math.min(2.6, Math.round((ui.zoom + 0.2) * 10) / 10);
    applyZoom();
    updateFloatingBar();
  });
  document.getElementById("btnZoomOut").addEventListener("click", () => {
    ui.zoom = Math.max(0.6, Math.round((ui.zoom - 0.2) * 10) / 10);
    applyZoom();
    updateFloatingBar();
  });
  document.getElementById("btnZoomFit").addEventListener("click", () => {
    ui.zoom = 1.0;
    applyZoom();
    updateFloatingBar();
  });

  document.getElementById("btnExample").addEventListener("click", () => {
    pushUndo();
    state = cloneState(CATALOG.default_layout);
    ui.selectedUid = null;
    saveLocal();
    renderAll();
    showToast("Ejemplo orientativo del manual restaurado");
  });

  document.getElementById("btnClear").addEventListener("click", () => {
    pushUndo();
    state.items = state.items.filter((it) => {
      const def = getDefinition(it);
      return it.kind === "vinyl" && def && def.preinstalled;
    });
    ui.selectedUid = null;
    saveLocal();
    renderAll();
    showToast("Paneles vaciados (solo queda el rótulo preinstalado)");
  });

  document.getElementById("btnDimensions").addEventListener("click", openDimensionsModal);
  document.getElementById("btnPrintDimensions").addEventListener("click", () => window.print());
  document.getElementById("btnExportPng").addEventListener("click", exportDesignPng);
  document.getElementById("btnShare").addEventListener("click", openShareModal);

  document.getElementById("btnCopyShareUrl").addEventListener("click", () => {
    const input = document.getElementById("shareUrlInput");
    input.select();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(input.value).then(() => showToast("Enlace copiado")).catch(() => {});
    } else {
      document.execCommand("copy");
      showToast("Enlace copiado");
    }
  });

  document.querySelectorAll(".modal-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.getAttribute("data-close")).classList.add("hidden");
    });
  });

  // Tabs & Sidebar Drag-and-Drop to Canvas (no click-to-add)
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      ui.activeTab = tab.getAttribute("data-tab");
      saveLocal();
      renderCatalog();
    });
  });

  function pulseDragHint() {
    if (!catalogDragHint) return;
    catalogDragHint.classList.remove("pulse");
    void catalogDragHint.offsetWidth;
    catalogDragHint.classList.add("pulse");
  }

  function isClientOverStage(clientX, clientY) {
    const vpRect = canvasViewport.getBoundingClientRect();
    if (
      clientX < vpRect.left ||
      clientX > vpRect.right ||
      clientY < vpRect.top ||
      clientY > vpRect.bottom
    ) {
      return false;
    }
    const pt = clientToSvgPoint(clientX, clientY);
    return pt.x >= -35 && pt.x <= TOTAL_W + 35 && pt.y >= -35 && pt.y <= PANEL_H + 35;
  }

  function updateCatalogDragGhost(clientX, clientY) {
    if (!catalogDrag || !dragGhost) return;
    const def = catalogDrag.def;
    const svgRect = svgEl.getBoundingClientRect();
    const pxPerMm = svgRect.width > 0 ? svgRect.width / 1718 : 0.5;
    const gw = Math.max(24, Math.round(def.width_mm * pxPerMm));
    const gh = Math.max(24, Math.round(def.height_mm * pxPerMm));
    dragGhost.style.width = `${gw}px`;
    dragGhost.style.height = `${gh}px`;
    dragGhost.style.left = `${clientX}px`;
    dragGhost.style.top = `${clientY}px`;
    const over = isClientOverStage(clientX, clientY);
    dragGhost.classList.toggle("outside-stage", !over);
    canvasViewport.classList.toggle("drop-ready", over);
  }

  function startCatalogPointerDown(e) {
    const delBtn = e.target.closest("[data-del-custom]");
    if (delBtn) {
      e.stopPropagation();
      deleteCustomDef(delBtn.getAttribute("data-del-custom"));
      return;
    }
    const card = e.target.closest("[data-drag-id]");
    if (!card) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;

    const kind = card.getAttribute("data-drag-kind");
    const defId = card.getAttribute("data-drag-id");
    let def = null;
    if (kind === "vinyl") def = vinylMap.get(defId);
    else if (kind === "hardware") def = hardwareMap.get(defId);
    else if (kind === "custom") def = getCustomDef(defId);
    if (!def) return;

    if (kind === "hardware" && countPlacedByDef(defId) >= (def.max_qty || 1)) {
      const existing = state.items.find((it) => it.def_id === defId);
      if (existing) {
        ui.selectedUid = existing.uid;
        renderCanvasAndInspector();
      }
      showToast("Ya está colocado en el panel (arrástralo directamente allí)");
      return;
    }

    if (e.pointerType === "mouse") {
      e.preventDefault();
    }

    catalogDrag = {
      pointerId: e.pointerId,
      pointerType: e.pointerType,
      kind,
      defId,
      def,
      startX: e.clientX,
      startY: e.clientY,
      started: false,
    };
  }

  catalogList.addEventListener("pointerdown", startCatalogPointerDown);
  customSavedList.addEventListener("pointerdown", startCatalogPointerDown);

  window.addEventListener("pointermove", (e) => {
    if (!catalogDrag || e.pointerId !== catalogDrag.pointerId) return;
    const dx = e.clientX - catalogDrag.startX;
    const dy = e.clientY - catalogDrag.startY;

    if (!catalogDrag.started) {
      // On touch, allow normal vertical list scrolling if user swipes vertically first
      if (catalogDrag.pointerType !== "mouse" && Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) {
        catalogDrag = null;
        return;
      }
      if (Math.hypot(dx, dy) < 6) return;

      catalogDrag.started = true;
      document.body.classList.add("is-dragging-catalog");
      const innerMarkup =
        catalogDrag.kind === "custom"
          ? buildCustomSvgInner(catalogDrag.def)
          : catalogDrag.def.svg_inner;
      dragGhost.innerHTML = `<svg viewBox="0 0 ${catalogDrag.def.width_mm} ${catalogDrag.def.height_mm}" xmlns="http://www.w3.org/2000/svg">${innerMarkup}</svg>`;
      dragGhost.classList.remove("hidden");
    }

    e.preventDefault();
    updateCatalogDragGhost(e.clientX, e.clientY);
  }, { passive: false });

  function finishCatalogDrag(e, cancelled) {
    if (!catalogDrag || e.pointerId !== catalogDrag.pointerId) return;
    const session = catalogDrag;
    catalogDrag = null;

    document.body.classList.remove("is-dragging-catalog");
    if (dragGhost) {
      dragGhost.classList.add("hidden");
      dragGhost.innerHTML = "";
    }
    canvasViewport.classList.remove("drop-ready");

    if (cancelled) return;

    if (!session.started) {
      // Pure click on sidebar card: do NOT add, gently highlight drag hint
      pulseDragHint();
      return;
    }

    if (isClientOverStage(e.clientX, e.clientY)) {
      const pt = clientToSvgPoint(e.clientX, e.clientY);
      placeItemAtSvgCoords(session.kind, session.defId, pt.x, pt.y);
    }
  }

  window.addEventListener("pointerup", (e) => finishCatalogDrag(e, false));
  window.addEventListener("pointercancel", (e) => finishCatalogDrag(e, true));

  // Custom tool form submit: save definition in browser storage so user can drag it onto any panel
  customForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const name = document.getElementById("customName").value.trim();
    const wMm = Math.round(parseFloat(document.getElementById("customWidth").value) * 10);
    const hMm = Math.round(parseFloat(document.getElementById("customHeight").value) * 10);
    const shape = document.getElementById("customShape").value;
    const color = document.getElementById("customColor").value;
    if (!name || !wMm || !hMm) return;

    const cid = "custom_" + Date.now().toString(36);
    pushUndo();
    state.customDefs.push({ id: cid, name, width_mm: wMm, height_mm: hMm, shape, color });
    document.getElementById("customName").value = "";
    saveLocal();
    renderAll();
    pulseDragHint();
    showToast(`«${name}» guardada · Arrástrala al panel para colocarla`);
  });

  // Floating bar actions
  floatingBar.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const act = btn.getAttribute("data-act");
    if (act === "rot-90") rotateSelectedBy(-90);
    else if (act === "rot+90") rotateSelectedBy(90);
    else if (act === "rot180") rotateSelectedBy(180);
    else if (act === "flip") flipSelected();
    else if (act === "split") splitSelectedModular();
    else if (act === "remove") removeSelected();
  });

  // Inspector controls
  function applyCoordInputs() {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    const def = sel ? getDefinition(sel) : null;
    if (!sel || !def) return;
    const xMm = parseFloat(inspX.value) * 10;
    const yMm = parseFloat(inspY.value) * 10;
    if (Number.isNaN(xMm) || Number.isNaN(yMm)) return;
    pushUndo();
    const p = getPanelForX(sel.cx);
    const m = getRotatedMetrics(sel.cx, sel.cy, def.width_mm, def.height_mm, sel.angle);
    sel.cx = round1(p.offset_x_mm + xMm + m.rotW / 2);
    sel.cy = round1(yMm + m.rotH / 2);
    saveLocal();
    renderCanvasAndInspector();
  }

  inspX.addEventListener("change", applyCoordInputs);
  inspY.addEventListener("change", applyCoordInputs);

  document.getElementById("inspRotM90").addEventListener("click", () => rotateSelectedBy(-90));
  document.getElementById("inspRotP90").addEventListener("click", () => rotateSelectedBy(90));
  document.getElementById("inspRot180").addEventListener("click", () => rotateSelectedBy(180));
  document.getElementById("inspRotReset").addEventListener("click", () => {
    pushUndo();
    setSelectedAngle(0);
  });
  document.getElementById("inspRotM15").addEventListener("click", () => rotateSelectedBy(-15));
  document.getElementById("inspRotP15").addEventListener("click", () => rotateSelectedBy(15));
  document.getElementById("inspFlipBtn").addEventListener("click", flipSelected);

  inspAngleRange.addEventListener("pointerdown", () => pushUndo());
  inspAngleRange.addEventListener("input", () => setSelectedAngle(Number(inspAngleRange.value)));
  inspAngleNum.addEventListener("change", () => {
    pushUndo();
    setSelectedAngle(Number(inspAngleNum.value));
  });

  inspSplitBtn.addEventListener("click", splitSelectedModular);
  inspRemoveBtn.addEventListener("click", removeSelected);
  inspDuplicateBtn.addEventListener("click", () => {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    if (!sel) return;
    pushUndo();
    const copy = cloneState(sel);
    copy.uid = `${sel.kind[0]}_${sel.def_id}_${Date.now().toString(36).slice(-4)}`;
    copy.cx = round1(copy.cx + 15);
    copy.cy = round1(copy.cy + 15);
    state.items.push(copy);
    ui.selectedUid = copy.uid;
    saveLocal();
    renderAll();
  });

  // Keyboard shortcuts
  window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      if (e.shiftKey) redo();
      else undo();
      return;
    }
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "y") {
      e.preventDefault();
      redo();
      return;
    }

    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    if (!sel) return;
    const def = getDefinition(sel);
    const isPre = sel.kind === "vinyl" && def && def.preinstalled;

    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removeSelected();
    } else if (!isPre && e.key.toLowerCase() === "r") {
      e.preventDefault();
      rotateSelectedBy(e.shiftKey ? -90 : 90);
    } else if (!isPre && ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
      e.preventDefault();
      pushUndo();
      const step = e.shiftKey ? 1 : 5;
      if (e.key === "ArrowLeft") sel.cx = round1(sel.cx - step);
      if (e.key === "ArrowRight") sel.cx = round1(sel.cx + step);
      if (e.key === "ArrowUp") sel.cy = round1(sel.cy - step);
      if (e.key === "ArrowDown") sel.cy = round1(sel.cy + step);
      saveLocal();
      renderCanvasAndInspector();
    }
  });

  window.addEventListener("resize", () => {
    applyZoom();
    updateFloatingBar();
  });

  window.addEventListener("beforeunload", saveLocal);

  // Boot
  loadInitialState();
  renderAll();
})();
"""


def _build_deploy_readme(cfg: dict[str, Any]) -> str:
    domain = str(cfg["project"].get("web_domain", "taller.kidux.org"))
    web_url = str(cfg["project"].get("web_url", f"https://{domain}"))
    n_items = len(cfg["vinyl_items"])
    return f"""# Despliegue del Planificador Web 1:1 — «EL TALLER DE CARLOS»

Esta carpeta `output/web/` es una aplicación **100% estática** (HTML5 + CSS + JavaScript puro, sin servidor ni dependencias externas) lista para publicar en **`{web_url}`** o abrir directamente en local con doble clic sobre `index.html`.

## Opción 1 — Publicar en GitHub Pages (`{domain}`)

1. Sube el contenido de `output/web/` a la rama `gh-pages` (o carpeta `/docs`) de tu repositorio de GitHub.
   - Ya incluye el archivo **`CNAME`** con `{domain}` y el archivo vacío **`.nojekyll`**.
2. En tu proveedor DNS para `kidux.org`, crea un registro **`CNAME`**:
   - **Host / Nombre:** `taller`
   - **Destino / Valor:** `<tu-usuario>.github.io`
3. En GitHub → *Settings → Pages*, activa **Enforce HTTPS** cuando el certificado de `{domain}` quede validado.

## Opción 2 — Publicar en Servidor Propio (Nginx / Caddy / Cloudflare Pages / Netlify)

Copia íntegramente el contenido de `output/web/` a la raíz web de `{domain}` (por ejemplo `/var/www/taller.kidux.org/`). Todas las rutas son relativas (`./...`), por lo que también funciona en cualquier subcarpeta.

Ejemplo mínimo en **Caddy**:
```caddy
{domain} {{
    root * /var/www/{domain}
    file_server
}}
```

## Cómo añadir futuras siluetas para Carlos (sincronización automática)

Actualmente el catálogo incluye **{n_items} piezas de vinilo** (iniciales y bajo demanda), todos los soportes del kit y los 12 imanes `zalati`.
Cuando diseñes una herramienta nueva para Carlos:
1. Añade su entrada en `config.json` (puedes marcar `"is_new": true` para mostrar la insignia **`¡NUEVA!`**) y su generador en `src/tool_silhouettes.py`.
2. Ejecuta:
   ```bash
   /opt/homebrew/bin/python3 src/build_all.py --all
   ```
3. Vuelve a subir `output/web/` a `{domain}`: la nueva herramienta aparecerá automáticamente en el catálogo interactivo a escala 1:1 sin editar una sola línea de HTML ni JS.
"""


def generate_web_planner(
    cfg: dict[str, Any],
    silhouettes_meta: dict[str, dict[str, Any]],
    web_dir: Path,
) -> dict[str, Any]:
    """Generate the complete static 1:1 web planner package in `output/web/`."""
    data_dir = web_dir / "data"
    assets_svg_dir = web_dir / "assets" / "svg"
    data_dir.mkdir(parents=True, exist_ok=True)
    assets_svg_dir.mkdir(parents=True, exist_ok=True)

    catalog_full = build_web_catalog_data(cfg, silhouettes_meta)
    raw_svgs: dict[str, str] = catalog_full.pop("_raw_svgs")

    # 1. Export clean standalone SVGs into assets/svg/
    for fname, svg_txt in raw_svgs.items():
        (assets_svg_dir / fname).write_text(svg_txt, encoding="utf-8")

    # 2. Export catalog.json & catalog_bundle.js (file:// & subpath safe)
    catalog_json_str = json.dumps(catalog_full, ensure_ascii=False, indent=2)
    catalog_json_path = data_dir / "catalog.json"
    catalog_json_path.write_text(catalog_json_str, encoding="utf-8")

    catalog_bundle_path = data_dir / "catalog_bundle.js"
    catalog_bundle_path.write_text(
        "// Auto-generated from config.json by src/web_planner_generator.py\n"
        f"window.TALLER_CATALOG = {catalog_json_str};\n",
        encoding="utf-8",
    )

    # 3. Export index.html, styles.css, app.js
    index_path = web_dir / "index.html"
    index_path.write_text(_build_index_html(cfg), encoding="utf-8")

    css_path = web_dir / "styles.css"
    css_path.write_text(_build_styles_css(), encoding="utf-8")

    js_path = web_dir / "app.js"
    js_path.write_text(_build_app_js(), encoding="utf-8")

    # 4. Export CNAME, .nojekyll, and README_DEPLOY.md
    domain = str(cfg["project"].get("web_domain", "taller.kidux.org")).strip()
    cname_path = web_dir / "CNAME"
    cname_path.write_text(f"{domain}\n", encoding="utf-8")

    nojekyll_path = web_dir / ".nojekyll"
    nojekyll_path.write_text("", encoding="utf-8")

    robots_lines = [
        "# Bloqueo total de indexación para buscadores y agentes de IA",
    ]
    for agent in [
        "Googlebot",
        "Google-Extended",
        "GoogleOther",
        "Bingbot",
        "DuckDuckBot",
        "GPTBot",
        "ChatGPT-User",
        "OAI-SearchBot",
        "ClaudeBot",
        "Claude-Web",
        "anthropic-ai",
        "PerplexityBot",
        "Perplexity-User",
        "CCBot",
        "Bytespider",
        "Applebot",
        "Applebot-Extended",
        "Meta-ExternalAgent",
        "Meta-ExternalFetcher",
        "FacebookBot",
        "Amazonbot",
        "Cohere-ai",
        "*",
    ]:
        robots_lines.extend([f"User-agent: {agent}", "Disallow: /", ""])
    robots_path = web_dir / "robots.txt"
    robots_path.write_text("\n".join(robots_lines), encoding="utf-8")

    readme_path = web_dir / "README_DEPLOY.md"
    readme_path.write_text(_build_deploy_readme(cfg), encoding="utf-8")

    return {
        "web_dir": web_dir,
        "index": index_path,
        "styles": css_path,
        "app_js": js_path,
        "catalog_json": catalog_json_path,
        "catalog_bundle": catalog_bundle_path,
        "cname": cname_path,
        "nojekyll": nojekyll_path,
        "readme": readme_path,
        "vinyl_count": len(catalog_full["vinyl_items"]),
        "sublabel_count": len(catalog_full["sublabel_items"]),
        "hardware_count": len(catalog_full["hardware_items"]),
    }
